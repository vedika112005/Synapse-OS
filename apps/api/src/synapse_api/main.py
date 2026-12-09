"""
SynapseOS API — Main Application
Endpoints:
  - POST /login              → JWT authentication
  - POST /register           → User registration (admin only)
  - POST /search             → RAG search pipeline
  - POST /upload-document    → Upload with conflict detection
  - GET  /resolve-conflict   → Approve/Reject via email link
  - POST /resolve-conflict-api → Approve/Reject via dashboard
  - GET  /pending-documents  → List pending conflict reviews
  - POST /ingest-drive       → Google Drive folder ingestion
  - POST /send-email         → Send email stub
  - GET  /audit-logs         → View audit trail
  - GET  /stats              → Knowledge base statistics
  - GET  /                   → Health check
"""

import sys
import io

# Force stdout and stderr to use UTF-8 encoding on Windows to prevent charmap codec errors
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import uuid
import json
import shutil
import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).resolve().parents[4] / ".env"
load_dotenv(dotenv_path=env_path)

print("\n" + "="*40)
print(">>> SYNAPSE_API MAIN.PY LOADED <<<")
print(f">>> LOCATION: {__file__}")
print("="*40 + "\n")

# Internal imports
from synapse_api.services.policy_service import verify_proposed_policy, save_direct_policy
from synapse_api.db.database import (
    init_database, get_user_by_email, create_user,
    save_pending_document, get_pending_document, update_pending_status,
    get_all_pending_documents, log_audit, get_audit_logs,
)
from synapse_api.auth.jwt_handler import (
    hash_password, verify_password, create_access_token,
    create_conflict_review_token, decode_token, get_current_user_from_token,
)
from synapse_api.rag.drive_ingest import DriveIngestor
from synapse_api.rag.retrieval import retrieve_documents
from synapse_api.db.chroma_client import upsert_document_chunks, get_collection
from synapse_api.cache.gptcache_client import init_gptcache
from synapse_api.services.conflict_detection import check_document_conflicts
from synapse_api.services.email_service import (
    send_conflict_notification, send_upload_result_notification,
    ADMIN_NOTIFICATION_EMAIL,
)
from synapse_api.services.contract_service import autonomous_contract_review, extract_text_from_image, REPORT_DIR
from synapse_api.services.governance_orchestrator import autonomous_governance_orchestrator

# ── Upload staging and storage ──
_PROJECT_ROOT = Path(__file__).resolve().parents[4]
UPLOAD_STAGING_DIR = str(_PROJECT_ROOT / "data" / "uploads_pending")
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
REPORT_DIR = str(_PROJECT_ROOT / "data" / "reports")
os.makedirs(UPLOAD_STAGING_DIR, exist_ok=True)
os.makedirs(STORAGE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

# ── Status Registry for Live Tracking ──
UPLOAD_STATUS = {} # Map upload_id -> { "stage": str, "details": str, "trace": list }

def update_live_status(upload_id: str, stage: str, details: str = "", thought: str = None):
    """Utility to update the real-time status and append thoughts to the trace."""
    if upload_id not in UPLOAD_STATUS:
        UPLOAD_STATUS[upload_id] = {"status": "processing", "stage": "init", "details": "", "trace": []}
    
    if stage:
        UPLOAD_STATUS[upload_id]["stage"] = stage
    if details:
        UPLOAD_STATUS[upload_id]["details"] = details
    if thought:
        UPLOAD_STATUS[upload_id]["trace"].append({
            "timestamp": datetime.datetime.now().isoformat(),
            "message": thought
        })
    # Update state if it is FINISHED
    if stage == "FINISHED":
        UPLOAD_STATUS[upload_id]["status"] = "completed"
    
    print(f"[STATUS-{upload_id[:8]}] {stage}: {thought or details}")

app = FastAPI(title="SynapseOS API", version="2.0.0")

# Access Debug Logger
@app.middleware("http")
async def dbg_logger(request: Request, call_next):
    with open(r"c:\SynapseOS\access_debug.txt", "a") as f:
        f.write(f"{datetime.datetime.now().isoformat()} - {request.method} {request.url}\n")
    return await call_next(request)

# CORS — Support local development and staging
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static File Access (PDFs & Reports) ──
@app.get("/files/{filename}")
async def get_file(filename: str):
    """Dynamic file server checking both staging and storage."""
    storage_path = os.path.join(STORAGE_DIR, filename)
    staging_path = os.path.join(UPLOAD_STAGING_DIR, filename)
    
    from fastapi.responses import FileResponse
    if os.path.exists(storage_path):
        return FileResponse(storage_path)
    if os.path.exists(staging_path):
        return FileResponse(staging_path)
        
    raise HTTPException(status_code=404, detail="File not found")

app.mount("/reports", StaticFiles(directory=REPORT_DIR), name="reports")


# ── Startup ──
@app.on_event("startup")
async def startup_event():
    init_database()
    init_gptcache()

    # Initialize Graph Database (Neo4j or NetworkX fallback)
    from synapse_api.db.graph_db import init_graph_db, sync_graph_from_sources
    init_graph_db()
    try:
        sync_graph_from_sources()
    except Exception as e:
        print(f"[WARN] Graph sync deferred: {e}")

    print("[OK] SynapseOS API v2.0 ready -- Database + Graph initialized.")


# ── Pydantic Models ──
class LoginRequest(BaseModel):
    model_config = {"extra": "ignore"}
    email: str
    password: str

class RegisterRequest(BaseModel):
    model_config = {"extra": "ignore"}
    email: str
    password: str
    role: str = "employee"
    department: str = "general"

class SearchQuery(BaseModel):
    model_config = {"extra": "ignore"}
    query: str
    user_role: str = "general"

class IngestDriveRequest(BaseModel):
    model_config = {"extra": "ignore"}
    folder_id: str
    service_account_json: str = "service_account.json"
    role_required: str = "general"

class EmailRequest(BaseModel):
    model_config = {"extra": "ignore"}
    user_email: str
    subject: str
    message: str

class SignupRequest(BaseModel):
    model_config = {"extra": "ignore"}
    email: str
    password: str
    department: str = "general"

class ConflictResolveRequest(BaseModel):
    model_config = {"extra": "ignore"}
    upload_id: str
    action: str  # "approve" or "reject"
    rejection_reason: str = ""

class PolicyVerifyRequest(BaseModel):
    model_config = {"extra": "ignore"}
    title: str
    content: str
    role_required: str = "general"

class PolicyPublishRequest(BaseModel):
    model_config = {"extra": "ignore"}
    title: str
    content: str
    department: str
    role_required: str = "general"


# ── Helper: Extract token from Authorization header ──
def _get_user_from_request(request: Request) -> Optional[dict]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        return get_current_user_from_token(token)
    return None


# ══════════════════════════════════════════
# HEALTH CHECK
# ══════════════════════════════════════════

@app.get("/")
async def root():
    return {
        "message": "Welcome to SynapseOS API v2.0 (Conflict Detection + JWT Auth Active)",
        "version": "2.0.0",
        "features": [
            "JWT Authentication",
            "Role-Based Access Control",
            "Document Conflict Detection",
            "Admin Email Approval Pipeline",
            "Audit Trail Logging",
            "Multi-Agent RAG Search",
        ],
    }


# ══════════════════════════════════════════
# AUTHENTICATION
# ══════════════════════════════════════════

@app.post("/login")
async def login(request_body: LoginRequest, request: Request):
    """Authenticate user and return JWT token."""
    user = get_user_by_email(request_body.email)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not verify_password(request_body.password, user["password_hash"]):
        log_audit(request_body.email, "LOGIN_FAILED", "Invalid password", request.client.host if request.client else None)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = create_access_token(user["email"], user["role"], user.get("department", "general"))
    log_audit(user["email"], "LOGIN_SUCCESS", f"Role: {user['role']}", request.client.host if request.client else None)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_email": user["email"],
        "user_role": user["role"],
        "department": user.get("department", "general"),
    }


@app.post("/signup")
async def signup(request_body: SignupRequest, request: Request):
    """Public signup. Creates a user with 'viewer' role by default."""
    existing = get_user_by_email(request_body.email)
    if existing:
        raise HTTPException(status_code=409, detail="Account with this email already exists.")

    pw_hash = hash_password(request_body.password)
    # Default newly signed up users to 'viewer' role as requested
    create_user(request_body.email, pw_hash, "viewer", request_body.department)
    log_audit(request_body.email, "USER_SIGNUP", f"New viewer account created. Dept: {request_body.department}",
              request.client.host if request.client else None)

    return {"status": "success", "message": "Account created successfully. You can now log in as a Viewer."}


@app.post("/register")
async def register(request_body: RegisterRequest, request: Request):
    """Register a new user. Requires admin token."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can register new users.")

    existing = get_user_by_email(request_body.email)
    if existing:
        raise HTTPException(status_code=409, detail="User with this email already exists.")

    pw_hash = hash_password(request_body.password)
    create_user(request_body.email, pw_hash, request_body.role, request_body.department)
    log_audit(user["email"], "USER_REGISTERED", f"New user: {request_body.email}, role: {request_body.role}",
              request.client.host if request.client else None)

    return {"status": "success", "message": f"User {request_body.email} registered with role: {request_body.role}"}


# ══════════════════════════════════════════
# SEARCH (RAG Pipeline)
# ══════════════════════════════════════════

@app.post("/search")
async def search(query: SearchQuery, request: Request):
    """Execute the multi-agent RAG search pipeline."""
    try:
        user_email = "anonymous"
        user = _get_user_from_request(request)
        if user:
            user_email = user["email"]
            query.user_role = user["role"]

        print(f"[SEARCH] Search: '{query.query}' [Role: {query.user_role}] [User: {user_email}]")
        result = retrieve_documents(query.query, query.user_role)

        log_audit(user_email, "SEARCH", json.dumps({
            "query": query.query, "results_count": len(result.get("sources", []))
        }), request.client.host if request.client else None)

        return result
    except Exception as e:
        print(f"[ERR] Search Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/verify-policy")
async def verify_policy(body: PolicyVerifyRequest, request: Request):
    """Verify a proposed policy for conflicts, risk, and category selection."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can verify policies.")
    
    try:
        result = verify_proposed_policy(body.title, body.content, body.role_required)
        return result
    except Exception as e:
        print(f"[ERR] Policy Verification Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create-policy-direct")
async def create_policy_direct(body: PolicyPublishRequest, request: Request):
    """Publish a drafted policy directly, auto-approving and superseding conflicts."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can publish policies directly.")
    
    try:
        result = save_direct_policy(
            title=body.title,
            content=body.content,
            department=body.department,
            role_required=body.role_required,
            reviewer_email=user["email"]
        )
        return result
    except Exception as e:
        print(f"[ERR] Policy Publish Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════
# DOCUMENT UPLOAD WITH CONFLICT DETECTION
# ══════════════════════════════════════════

@app.get("/upload-status/{upload_id}")
async def get_upload_status(upload_id: str):
    """Fetch current processing stage for a document."""
    if upload_id not in UPLOAD_STATUS:
        return {"id": upload_id, "status": "unknown"}
    return UPLOAD_STATUS[upload_id]

@app.get("/governance-decisions")
async def get_governance_decisions():
    """Retrieve full history of autonomous governance decisions."""
    from synapse_api.db.database import get_all_pending_documents
    docs = get_all_pending_documents(include_all=True)
    
    decisions = []
    for d in docs:
        details = {}
        if d.get("conflict_details"):
            try:
                details = json.loads(d["conflict_details"])
            except:
                pass
        
        # Include documents processed by AI or standard ones to ensure dashboard is populated
        # 'autonomous_governance' is a priority, but we also show general 'decision' entries
        is_gov = d.get("conflict_type") == "autonomous_governance"
        has_decision = details.get("decision") or d.get("status") in ("approved", "rejected")
        
        if is_gov or has_decision:
            decisions.append({
                "id": d["upload_id"],
                "file_name": d["file_name"],
                "timestamp": d["created_at"],
                "decision": details.get("decision", d["status"]),
                "reason": details.get("reason", "Standard ingestion and policy alignment verification."),
                "report_url": f"http://localhost:8000/reports/{os.path.basename(details.get('report_path', ''))}" if details.get("report_path") else None
            })
    return decisions

@app.post("/upload-document")
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    uploader_email: str = Form("anonymous@synapseos.com"),
    role_required: str = Form("user"),
):
    """
    Upload a document with pre-ingestion conflict detection.
    1. Extract text and generate chunks
    2. Check against ChromaDB for conflicts
    3. If conflict → hold in pending queue + email admin
    4. If no conflict → ingest immediately
    """
    try:
        upload_id = str(uuid.uuid4())
        UPLOAD_STATUS[upload_id] = {
            "status": "processing",
            "stage": "INITIATING",
            "details": "Initializing upload session...",
            "trace": []
        }

        # Internal helper to get user from request
        def _get_user_from_request_local(req: Request):
            try:
                auth_header = req.headers.get("Authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header.split(" ")[1]
                    return get_current_user_from_token(token)
            except:
                return None
            return None

        current_user = _get_user_from_request_local(request)

        # Save uploaded file to staging
        file_path = os.path.join(UPLOAD_STAGING_DIR, f"{upload_id}_{file.filename}")
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        # Start processing in background 
        background_tasks.add_task(
            process_document_in_background,
            upload_id=upload_id,
            file_name=file.filename,
            file_path=file_path,
            uploader_email=uploader_email,
            role_required=role_required,
            request_headers=dict(request.headers),
            current_user_email=current_user["email"] if current_user else uploader_email
        )

        return {
            "status": "processing",
            "upload_id": upload_id,
            "message": "Document upload initiated. Processing in background."
        }
    except Exception as e:
        print(f"[REASONING ERR] {e}")
        raise HTTPException(status_code=500, detail=str(e))

def process_document_in_background(
    upload_id: str,
    file_name: str,
    file_path: str,
    uploader_email: str,
    role_required: str,
    request_headers: dict,
    current_user_email: str
):
    """Heavy lifting moved to background task to allow for real-time status polling."""
    try:
        update_live_status(upload_id, "EXTRACTING_TEXT", f"Extracting text from {file_name}...", "Initializing PyMuPDF logic for deep-scan extraction.")
        
        # Extract text 
        from synapse_api.rag.drive_ingest import DriveIngestor, infer_document_type, extract_effective_date
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        import io
        
        ext = os.path.splitext(file_name)[1].lower()
        mime_map = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".txt": "text/plain",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        mime_type = mime_map.get(ext)
        
        text = ""
        is_image = ext in (".jpg", ".jpeg", ".png")
        
        with open(file_path, "rb") as fh:
            file_bytes = io.BytesIO(fh.read())
            if mime_type == "text/plain":
                text = file_bytes.read().decode("utf-8", errors="ignore")
            elif mime_type == "application/pdf":
                import fitz
                import concurrent.futures
                
                doc = fitz.open(stream=file_bytes, filetype="pdf")
                pages = []
                
                def _proc_img(img_bytes, ext):
                    try:
                        return extract_text_from_image(img_bytes, f"image.{ext}")
                    except Exception:
                        return ""
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
                    for page in doc:
                        page_text = page.get_text()
                        if page_text:
                            pages.append(page_text)
                            
                        img_futures = []
                        for img_info in page.get_images(full=True):
                            xref, width, height = img_info[0], img_info[2], img_info[3]
                            if width > 120 and height > 120:  # Ignore tracking pixels/small logos
                                base_img = doc.extract_image(xref)
                                img_futures.append(executor.submit(_proc_img, base_img["image"], base_img["ext"]))
                        
                        for future in concurrent.futures.as_completed(img_futures):
                            res = future.result()
                            if res: pages.append(res)
                text = "\n".join(pages)
                doc.close()
            elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                import docx
                import concurrent.futures
                doc = docx.Document(file_bytes)
                text = "\n".join([p.text for p in doc.paragraphs if p.text])
                
                def _proc_img(img_data, name):
                    try:
                        return extract_text_from_image(img_data, name)
                    except Exception:
                        return ""
                        
                with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
                    img_futures = []
                    for rel in doc.part.rels.values():
                        if "image" in rel.target_ref:
                            img_futures.append(executor.submit(_proc_img, rel.target_part.blob, rel.target_ref.split("/")[-1]))
                    for future in concurrent.futures.as_completed(img_futures):
                        res = future.result()
                        if res: text += "\n" + res
            elif is_image:
                text = extract_text_from_image(file_bytes.getvalue(), file_name)

        if not text.strip():
            UPLOAD_STATUS[upload_id]["status"] = "error"
            UPLOAD_STATUS[upload_id]["details"] = "Could not extract any text."
            if os.path.exists(file_path): os.remove(file_path)
            return

        doc_type = infer_document_type(file_name, text)
        filename_lower = file_name.lower()
        content_lower = text.lower()
        
        update_live_status(upload_id, "AI_ORCHESTRATOR", "Initializing multi-agent governance orchestrator...")
        cb = lambda uid, st, dt, th: update_live_status(upload_id, st, dt, th)
        
        gov_result = autonomous_governance_orchestrator(
            upload_id=upload_id,
            title=file_name,
            content=text,
            uploader_email=uploader_email,
            status_callback=cb
        )

        UPLOAD_STATUS[upload_id]["status"] = "completed"
        UPLOAD_STATUS[upload_id]["stage"] = "FINISHED"
        UPLOAD_STATUS[upload_id]["details"] = f"Ingestion complete. Verdict: {gov_result['status'].upper()}"
        UPLOAD_STATUS[upload_id]["result"] = gov_result
        
        # If approved, perform background chunking and indexing
        if gov_result["status"] == "approved":
            from langchain_text_splitters import RecursiveCharacterTextSplitter
            from synapse_api.rag.drive_ingest import extract_effective_date
            
            splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
            chunks = splitter.split_text(text)
            
            effective_date = extract_effective_date(text)
            now_iso = datetime.datetime.utcnow().isoformat() + "Z"
            timestamp_resolved = effective_date if effective_date else now_iso
            
            metadata = {
                "document_id": upload_id,
                "file_name": file_name,
                "role_required": role_required,
                "timestamp_resolved": timestamp_resolved,
                "document_type": gov_result.get("category", "General")
            }
            
            prepared_chunks = [f"DOC: {file_name}\nCATEGORY: {gov_result.get('category')}\n{c}" for c in chunks]
            prepared_metas = [metadata for _ in chunks]
            upsert_document_chunks(prepared_chunks, prepared_metas)
            print(f"[ORCHESTRATOR] {len(chunks)} chunks indexed for {file_name}")

            # Change status to ingested for UI
            gov_result["status"] = "ingested"
            gov_result["message"] = "Document was approved and indexed successfully."
            
            if os.path.exists(file_path): os.remove(file_path)

        elif gov_result["status"] in ("rejected", "irrelevant"):
            # Informational email logic that the AI blocked the file
            try:
                send_upload_result_notification(
                    user_email=uploader_email,
                    file_name=file_name,
                    approved=False,
                    reason=gov_result.get("reason", "Rejected by Autonomous Governance AI.")
                )
            except Exception as mail_err:
                print(f"[Email Warning] {mail_err}")
                
            if os.path.exists(file_path): os.remove(file_path)
        return

    except Exception as e:
        UPLOAD_STATUS[upload_id]["status"] = "error"
        UPLOAD_STATUS[upload_id]["details"] = f"Fatal Error: {str(e)}"
    return {
        "status": "processing",
        "upload_id": upload_id,
        "message": "Document upload initiated. Processing in background."
    }




# ══════════════════════════════════════════
# CONFLICT RESOLUTION
# ══════════════════════════════════════════

@app.get("/resolve-conflict", response_class=HTMLResponse)
async def resolve_conflict_via_email(
    token: str = Query(...),
    action: str = Query(...),
    request: Request = None,
):
    """
    Resolve a conflict via the email action link.
    The link contains a signed JWT token that identifies the upload.
    """
    print(f"[LINK] [INBOUND] Conflict Resolution Request: action={action}")
    
    payload = decode_token(token)
    if not payload:
        print("[ERR] [JWT] Token decoding failed or expired.")
        return HTMLResponse(_result_html("[ERR] Invalid or Expired Link",
            "This conflict review link is invalid or has expired. Please contact the system administrator."), status_code=400)

    if payload.get("type") != "conflict_review":
        print(f"[ERR] [JWT] Invalid token type: {payload.get('type')}")
        return HTMLResponse(_result_html("[ERR] Security Error", "Invalid token type for conflict resolution."), status_code=400)

    upload_id = payload["upload_id"]
    admin_email = payload["admin_email"]
    
    print(f"[CLIP] [AUTH] Token verified for Upload ID: {upload_id} by {admin_email}")
    
    pending = get_pending_document(upload_id)

    if not pending:
        print(f"[?] [DB] Pending document {upload_id} not found in database.")
        return HTMLResponse(_result_html("[?] Document Not Found",
            "This document is no longer in the review queue. It may have already been processed."), status_code=404)

    if pending["status"] != "pending_review":
        print(f"[INFO] [DB] Document {upload_id} already has status: {pending['status']}")
        return HTMLResponse(_result_html("[INFO] Already Processed",
            f"This document was already {pending['status']} by {pending.get('reviewed_by', 'someone')}."))

    try:
        if action == "approve":
            print(f"[GO] [WORKFLOW] Starting approval ingestion for {upload_id}...")
            _approve_document(upload_id, pending, admin_email)
            print(f"[OK] [WORKFLOW] Approval sequence complete.")
            return HTMLResponse(_result_html("[OK] Document Approved",
                f"'{pending['file_name']}' has been approved and ingested into the SynapseOS knowledge base."))

        elif action == "reject":
            print(f"[STOP] [WORKFLOW] Starting rejection for {upload_id}...")
            _reject_document(upload_id, pending, admin_email)
            print(f"[OK] [WORKFLOW] Rejection sequence complete.")
            return HTMLResponse(_result_html("[ERR] Document Rejected",
                f"'{pending['file_name']}' has been rejected. The uploader has been notified."))
    except Exception as e:
        print(f"[FIRE] [CRITICAL ERROR] Conflict resolution failed for upload {upload_id}: {e}")
        import traceback
        traceback.print_exc()
        return HTMLResponse(_result_html("[FIRE] System Error", f"An internal error occurred while processing '{action}': {str(e)}"), status_code=500)

    return HTMLResponse(_result_html("[WARN] Invalid Action",
        "Action must be 'approve' or 'reject'."), status_code=400)


@app.post("/resolve-conflict-api")
async def resolve_conflict_api(body: ConflictResolveRequest, request: Request):
    """Resolve a conflict via the admin dashboard (API call)."""
    user = _get_user_from_request(request)
    print(f"[DEBUG resolve-conflict-api] _get_user_from_request returned: {user}")
    auth_header = request.headers.get("Authorization", "MISSING")
    print(f"[DEBUG resolve-conflict-api] Auth header: {auth_header[:20] if auth_header else 'None'}...")
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail=f"Only admins can resolve conflicts. User={user}")

    pending = get_pending_document(body.upload_id)
    if not pending:
        raise HTTPException(status_code=404, detail="Pending document not found.")

    if pending["status"] != "pending_review":
        raise HTTPException(status_code=400, detail=f"Document already {pending['status']}.")

    print(f"[API] [INBOUND] Resolve Conflict: ID={body.upload_id}, Action={body.action}")
    if body.action == "approve":
        print(f"[API] Approving document...")
        _approve_document(body.upload_id, pending, user["email"])
        print(f"[API] Approval SUCCESS")
        return {"status": "approved", "message": f"'{pending['file_name']}' has been approved and ingested."}

    elif body.action == "reject":
        print(f"[API] Rejecting document...")
        _reject_document(body.upload_id, pending, user["email"], body.rejection_reason)
        print(f"[API] Rejection SUCCESS")
        return {"status": "rejected", "message": f"'{pending['file_name']}' has been rejected."}

    raise HTTPException(status_code=400, detail="Action must be 'approve' or 'reject'.")


def _approve_document(upload_id: str, pending: dict, admin_email: str):
    """Approve: ingest the pending document and mark old as superseded."""
    from synapse_api.rag.drive_ingest import infer_document_type, extract_effective_date
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    import io

    file_path = pending["file_path"]
    file_name = pending["file_name"]

    # Re-extract text from the staged file
    text = ""
    ext = os.path.splitext(file_name)[1].lower()
    if os.path.exists(file_path):
        with open(file_path, "rb") as fh:
            file_bytes = io.BytesIO(fh.read())
            if ext == ".txt":
                text = file_bytes.read().decode("utf-8", errors="ignore")
            elif ext == ".pdf":
                import pypdf
                reader = pypdf.PdfReader(file_bytes)
                text = "\n".join([p.extract_text() for p in reader.pages if p.extract_text()])
            elif ext == ".docx":
                import docx
                doc = docx.Document(file_bytes)
                text = "\n".join([p.text for p in doc.paragraphs if p.text])

    if not text.strip():
        update_pending_status(upload_id, "error", admin_email, "Could not re-extract text")
        return

    # Optimized chunking for approval
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_text(text)

    doc_type = infer_document_type(file_name, text)
    effective_date = extract_effective_date(text)
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    timestamp_resolved = effective_date if effective_date else now_iso

    # Extract original uploader settings from conflict details
    conflict_details = json.loads(pending.get("conflict_details", "{}"))
    original_meta = conflict_details.get("new_metadata", {})
    original_role = original_meta.get("role_required", "user")

    # Ingest chunks
    prepared_chunks = []
    prepared_metas = []
    for idx, chunk in enumerate(chunks):
        contextual = f"\nDocument: {file_name}\nDocument Type: {doc_type}\nLast Updated: {timestamp_resolved}\nChunk: {idx + 1}\n\n{chunk}\n"
        meta = {
            "document_id": upload_id,
            "file_name": file_name,
            "drive_link": "",
            "role_required": original_role,
            "last_modified_utc": now_iso,
            "effective_date": effective_date or "",
            "timestamp_resolved": timestamp_resolved,
            "document_type": doc_type,
            "chunk_number": idx + 1,
            "superseded": "false",
        }
        prepared_chunks.append(contextual)
        prepared_metas.append(meta)

    print(f"[DNA] Ingesting {len(prepared_chunks)} approved chunks for '{file_name}' with role '{original_role}'...")
    upsert_document_chunks(prepared_chunks, prepared_metas)

    # Mark old conflicting document as superseded in ChromaDB
    conflict_details = json.loads(pending.get("conflict_details", "{}"))
    _mark_superseded(conflict_details, file_name)

    # Update DB status
    update_pending_status(upload_id, "approved", admin_email)

    # Clean up staged file
    if os.path.exists(file_path):
        os.remove(file_path)

    # Notify uploader
    send_upload_result_notification(pending["uploaded_by"], file_name, approved=True)
    log_audit(admin_email, "CONFLICT_APPROVED", json.dumps({"upload_id": upload_id, "file": file_name}))

    print(f"[OK] Document '{file_name}' approved and ingested by {admin_email}")


def _reject_document(upload_id: str, pending: dict, admin_email: str, reason: str = ""):
    """Reject: remove the pending document and notify the uploader."""
    file_path = pending["file_path"]
    file_name = pending["file_name"]
    rejection_msg = reason or "Document doesn't match the organization's rules."

    # Update DB status
    update_pending_status(upload_id, "rejected", admin_email, rejection_msg)

    # Clean up staged file
    if os.path.exists(file_path):
        os.remove(file_path)

    # Notify uploader
    send_upload_result_notification(pending["uploaded_by"], file_name, approved=False, reason=rejection_msg)
    log_audit(admin_email, "CONFLICT_REJECTED", json.dumps({"upload_id": upload_id, "file": file_name, "reason": rejection_msg}))

    print(f"[ERR] Document '{file_name}' rejected by {admin_email}: {rejection_msg}")


def _mark_superseded(conflict_report: dict, new_file_name: str):
    """Mark old conflicting documents as superseded in ChromaDB metadata."""
    try:
        collection = get_collection()
        for conflict in conflict_report.get("conflicting_documents", []):
            old_file = conflict.get("existing_file_name", "")
            if not old_file:
                continue

            # Query for old document's chunks
            results = collection.get(
                where={"file_name": old_file},
                include=["metadatas"],
            )

            if results and results.get("ids"):
                updated_metas = []
                for meta in results["metadatas"]:
                    meta["superseded"] = "true"
                    meta["superseded_by"] = new_file_name
                    updated_metas.append(meta)

                collection.update(
                    ids=results["ids"],
                    metadatas=updated_metas,
                )
                print(f"[PIN] Marked {len(results['ids'])} chunks of '{old_file}' as superseded by '{new_file_name}'")
    except Exception as e:
        print(f"[WARN] Could not mark superseded: {e}")


def _result_html(title: str, message: str) -> str:
    """Generate a simple HTML result page for email link actions."""
    return f"""
    <html>
    <body style="font-family: -apple-system, sans-serif; display: flex; justify-content: center; align-items: center; min-height: 100vh; background: #f1f5f9;">
        <div style="background: white; border-radius: 16px; padding: 40px; max-width: 500px; text-align: center; box-shadow: 0 4px 24px rgba(0,0,0,0.08);">
            <h1 style="font-size: 24px; margin-bottom: 12px;">{title}</h1>
            <p style="color: #64748b; font-size: 15px; line-height: 1.6;">{message}</p>
            <a href="http://localhost:3000" style="display: inline-block; margin-top: 20px; background: #1e293b; color: white; padding: 10px 24px; border-radius: 8px; text-decoration: none; font-weight: 500;">
                Go to SynapseOS
            </a>
        </div>
    </body>
    </html>
    """


@app.delete("/document/{upload_id}")
async def delete_document(upload_id: str, request: Request):
    """Admin-only endpoint to permanently delete a document from the system."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Only admins can delete documents.")
        
    from synapse_api.db.database import get_connection
    from synapse_api.db.chroma_client import get_collection
    
    conn = get_connection()
    doc = conn.execute("SELECT * FROM pending_documents WHERE upload_id = ?", (upload_id,)).fetchone()
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")
    doc = dict(doc)
    
    # 1. FS Cleanup
    import os
    if doc.get("file_path") and os.path.exists(doc["file_path"]):
        try: os.remove(doc["file_path"])
        except: pass
    final_dest = os.path.join(STORAGE_DIR, f"{upload_id}_{doc['file_name']}")
    if os.path.exists(final_dest):
        try: os.remove(final_dest)
        except: pass

    # 2. Vector DB Cleanup
    try:
        col = get_collection()
        # Use a scoped deletion by document metadata
        results = col.get(where={"document_id": upload_id})
        if results and results.get("ids"):
             col.delete(ids=results["ids"])
    except Exception as e:
        print("[WARN] Vector DB Delete Error:", e)

    # 3. Knowledge Graph Cleanup
    try:
        from synapse_api.db.graph_db import delete_document_node
        delete_document_node(doc["file_name"])
    except Exception as e:
        print("[WARN] Graph DB Delete Error:", e)

    # 4. SQLite Cleanup
    conn.execute("DELETE FROM pending_documents WHERE upload_id = ?", (upload_id,))
    conn.commit()
    conn.close()
    
    return {"status": "success", "message": "Document totally wiped from knowledge base."}

@app.get("/all-documents")
async def get_all_documents(request: Request):
    """Retrieve all ingested documents (approved or pending) for the Enterprise Vault."""
    user = _get_user_from_request(request)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    from synapse_api.db.database import get_connection
    conn = get_connection()
    # Return all documents that haven't been deleted
    docs = conn.execute("SELECT upload_id, file_name, uploaded_by, created_at, status FROM pending_documents ORDER BY created_at DESC").fetchall()
    conn.close()
    
    result = []
    for d in docs:
        result.append({
            "upload_id": d["upload_id"],
            "file_name": d["file_name"],
            "uploaded_by": d["uploaded_by"],
            "created_at": d["created_at"],
            "status": d["status"],
            "download_url": f"http://localhost:8000/files/{d['upload_id']}_{d['file_name']}"
        })
    return {"documents": result}

# ══════════════════════════════════════════
# PENDING DOCUMENTS & AUDIT
# ══════════════════════════════════════════

@app.get("/pending-documents")
async def list_pending_documents(request: Request):
    """List all documents for an admin. Shows full history for governance."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Unauthorized access to governance queue.")
        
    return {"pending_documents": get_all_pending_documents(include_all=True)}


@app.get("/audit-logs")
async def get_audit_logs(limit: int = 50):
    """Retrieve system audit logs."""
    from synapse_api.db.database import get_audit_logs as fetch_audit_logs
    logs = fetch_audit_logs(limit=limit)
    return {"audit_logs": logs}


@app.get("/my-submissions")
async def list_my_submissions(request: Request):
    """Returns the full history of documents uploaded by the currently logged-in user."""
    user = _get_user_from_request(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required.")

    # Show full history (Approved, Rejected, Pending) for the user
    all_docs = get_all_pending_documents(include_all=True)
    my_docs = [p for p in all_docs if p["uploaded_by"] == user["email"]]
    
    return {"submissions": my_docs}


@app.get("/users")
async def list_users(request: Request):
    """List all registered users. Admin only."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required.")
    
    # We'll return a simple list of emails and roles from the DB
    # Note: In database.py, we only have get_user_by_email currently.
    # I'll add a fetch_all_users to database.py shortly.
    from synapse_api.db.database import fetch_all_users
    return {"users": fetch_all_users()}


@app.get("/stats")
async def get_stats():
    """Get knowledge base statistics."""
    try:
        collection = get_collection()
        total_chunks = collection.count()
    except Exception:
        total_chunks = 0

    pending = get_all_pending_documents()

    return {
        "total_chunks_in_knowledge_base": total_chunks,
        "pending_conflict_reviews": len(pending),
        "version": "2.0.0",
    }


@app.get("/analytics")
async def get_analytics(request: Request):
    """
    Brain Health Monitor — Comprehensive Analytics for SynapseOS.
    Returns: Trust Score, conflict stats, department insights, activity timeline, upload trends.
    """
    from synapse_api.db.database import get_connection, get_all_pending_documents, get_audit_logs as fetch_audit_logs

    # 1. Knowledge Base Stats
    try:
        collection = get_collection()
        total_chunks = collection.count()

        # Get unique document count and document types from ChromaDB
        all_meta = collection.get(include=["metadatas"])
        unique_docs = set()
        doc_types = {}
        superseded_count = 0
        for meta in all_meta.get("metadatas", []):
            fname = meta.get("file_name", "unknown")
            unique_docs.add(fname)
            dtype = meta.get("document_type", "unknown")
            doc_types[dtype] = doc_types.get(dtype, 0) + 1
            if meta.get("superseded") == "true":
                superseded_count += 1
    except Exception as e:
        print(f"Analytics ChromaDB error: {e}")
        total_chunks = 0
        unique_docs = set()
        doc_types = {}
        superseded_count = 0

    # 2. Submission Statistics from SQLite
    conn = get_connection()
    total_submissions = conn.execute("SELECT COUNT(*) FROM pending_documents").fetchone()[0]
    approved_count = conn.execute("SELECT COUNT(*) FROM pending_documents WHERE status = 'approved'").fetchone()[0]
    rejected_count = conn.execute("SELECT COUNT(*) FROM pending_documents WHERE status = 'rejected'").fetchone()[0]
    pending_count = conn.execute("SELECT COUNT(*) FROM pending_documents WHERE status = 'pending_review'").fetchone()[0]

    # 3. Department Conflict Breakdown (which uploaders have the most conflicts)
    dept_rows = conn.execute("""
        SELECT u.department, 
               COUNT(pd.id) as total_uploads,
               SUM(CASE WHEN pd.status = 'approved' THEN 1 ELSE 0 END) as approved,
               SUM(CASE WHEN pd.status = 'rejected' THEN 1 ELSE 0 END) as rejected,
               SUM(CASE WHEN pd.status = 'pending_review' THEN 1 ELSE 0 END) as pending
        FROM pending_documents pd
        LEFT JOIN users u ON pd.uploaded_by = u.email
        GROUP BY u.department
        ORDER BY total_uploads DESC
    """).fetchall()
    department_stats = [dict(r) for r in dept_rows]

    # 4. Top Contributors
    contributor_rows = conn.execute("""
        SELECT uploaded_by, 
               COUNT(*) as total_uploads,
               SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
               SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected
        FROM pending_documents
        GROUP BY uploaded_by
        ORDER BY total_uploads DESC
        LIMIT 10
    """).fetchall()
    top_contributors = [dict(r) for r in contributor_rows]

    # 5. Recent Activity Timeline (last 20 audit events)
    activity_rows = conn.execute("""
        SELECT timestamp, user_email, event_type, details
        FROM audit_logs
        ORDER BY timestamp DESC
        LIMIT 20
    """).fetchall()
    activity_timeline = [dict(r) for r in activity_rows]

    # 6. Upload Trend (last 7 days)
    trend_rows = conn.execute("""
        SELECT DATE(created_at) as day, COUNT(*) as uploads
        FROM pending_documents
        WHERE created_at >= datetime('now', '-7 days')
        GROUP BY DATE(created_at)
        ORDER BY day ASC
    """).fetchall()
    upload_trend = [dict(r) for r in trend_rows]

    # 7. User Stats
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    admin_count = conn.execute("SELECT COUNT(*) FROM users WHERE role IN ('admin', 'super_admin')").fetchone()[0]
    conn.close()

    # 8. Trust Score Calculation
    # Formula: (approved / total_submissions) * 80 + (active_chunks_ratio) * 20
    if total_submissions > 0:
        approval_ratio = approved_count / total_submissions
    else:
        approval_ratio = 1.0  # No submissions = perfect score

    if total_chunks > 0:
        active_ratio = (total_chunks - superseded_count) / total_chunks
    else:
        active_ratio = 1.0

    trust_score = round(approval_ratio * 80 + active_ratio * 20, 1)
    trust_score = min(trust_score, 100.0)

    # Trust grade
    if trust_score >= 90:
        trust_grade = "A+"
    elif trust_score >= 80:
        trust_grade = "A"
    elif trust_score >= 70:
        trust_grade = "B"
    elif trust_score >= 60:
        trust_grade = "C"
    else:
        trust_grade = "D"

    return {
        "trust_score": trust_score,
        "trust_grade": trust_grade,
        "knowledge_base": {
            "total_chunks": total_chunks,
            "unique_documents": len(unique_docs),
            "superseded_chunks": superseded_count,
            "active_chunks": total_chunks - superseded_count,
            "document_types": doc_types,
        },
        "governance": {
            "total_submissions": total_submissions,
            "approved": approved_count,
            "rejected": rejected_count,
            "pending": pending_count,
            "approval_rate": round(approval_ratio * 100, 1) if total_submissions > 0 else 0,
        },
        "department_stats": department_stats,
        "top_contributors": top_contributors,
        "activity_timeline": activity_timeline,
        "upload_trend": upload_trend,
        "users": {
            "total": total_users,
            "admins": admin_count,
            "contributors": total_users - admin_count,
        }
    }


@app.get("/knowledge-graph")
async def get_knowledge_graph(request: Request):
    """
    Knowledge Graph powered by Neo4j / NetworkX.
    Returns nodes (documents) and edges (relationships) from the graph database.
    """
    from synapse_api.db.graph_db import query_full_graph, is_using_neo4j, sync_graph_from_sources
    # Sync graph first to capture any newly ingested documents
    sync_graph_from_sources()
    result = query_full_graph()
    result["backend"] = "neo4j" if is_using_neo4j() else "networkx"
    return result


@app.get("/knowledge-graph/centrality")
async def get_centrality(request: Request):
    """Graph centrality analysis — find the most important documents."""
    from synapse_api.db.graph_db import query_central_documents, sync_graph_from_sources
    sync_graph_from_sources()
    return {"central_documents": query_central_documents(limit=10)}


@app.get("/knowledge-graph/communities")
async def get_communities(request: Request):
    """Graph community detection — find document clusters."""
    from synapse_api.db.graph_db import query_graph_communities
    return {"communities": query_graph_communities()}


@app.get("/knowledge-graph/neighbors/{file_name:path}")
async def get_neighbors(file_name: str, depth: int = 2, request: Request = None):
    """Find all documents within N hops of a document."""
    from synapse_api.db.graph_db import query_document_neighbors
    return {"neighbors": query_document_neighbors(file_name, depth)}


@app.get("/knowledge-graph/path")
async def get_path(doc_a: str, doc_b: str, request: Request = None):
    """Find the shortest path between two documents."""
    from synapse_api.db.graph_db import query_conflict_paths
    return query_conflict_paths(doc_a, doc_b)


@app.get("/gap-analysis")
async def get_gap_analysis(request: Request):
    """
    Smart Gap Analysis: Identifies missing knowledge areas in the organization.
    Compares existing document categories against an enterprise knowledge framework.
    """
    # Enterprise Knowledge Framework - What a complete organization should have
    knowledge_framework = {
        "HR & People": {
            "expected": [
                "Employee Handbook",
                "Leave Policy",
                "Remote Work Policy",
                "Code of Conduct",
                "Anti-Harassment Policy",
                "Compensation & Benefits",
                "Performance Review Process",
                "Onboarding Guide",
                "Termination Procedures",
                "Diversity & Inclusion Policy",
            ],
            "icon": "people",
            "priority": "critical",
        },
        "Legal & Compliance": {
            "expected": [
                "Data Privacy Policy (GDPR/CCPA)",
                "Terms of Service",
                "NDA Template",
                "Intellectual Property Policy",
                "Regulatory Compliance Guide",
                "Vendor Agreement Template",
                "Whistleblower Policy",
            ],
            "icon": "legal",
            "priority": "critical",
        },
        "Finance & Operations": {
            "expected": [
                "Expense Policy",
                "Procurement Guidelines",
                "Budget Approval Process",
                "Travel Policy",
                "Asset Management",
                "Invoice Processing",
            ],
            "icon": "finance",
            "priority": "high",
        },
        "IT & Security": {
            "expected": [
                "Information Security Policy",
                "Acceptable Use Policy",
                "Incident Response Plan",
                "Disaster Recovery Plan",
                "Password Policy",
                "BYOD Policy",
                "Software Licensing",
            ],
            "icon": "security",
            "priority": "critical",
        },
        "Product & Engineering": {
            "expected": [
                "Technical Architecture Doc",
                "API Documentation",
                "Coding Standards",
                "Release Process",
                "QA Testing Guidelines",
                "System Requirements",
            ],
            "icon": "engineering",
            "priority": "medium",
        },
        "Sales & Marketing": {
            "expected": [
                "Brand Guidelines",
                "Sales Playbook",
                "Pricing Strategy",
                "Customer Success Handbook",
                "Social Media Policy",
            ],
            "icon": "marketing",
            "priority": "medium",
        },
    }

    # Get existing documents
    try:
        collection = get_collection()
        all_data = collection.get(include=["metadatas", "documents"])
        all_metas = all_data.get("metadatas", [])
        all_docs = all_data.get("documents", [])
    except Exception:
        all_metas = []
        all_docs = []

    # Build a text corpus of existing knowledge for matching
    existing_docs = set()
    existing_text_corpus = ""
    doc_types_found = set()
    for meta in all_metas:
        existing_docs.add(meta.get("file_name", ""))
        doc_types_found.add(meta.get("document_type", ""))

    for doc in all_docs[:200]:  # Sample first 200 chunks for topic detection
        if doc:
            existing_text_corpus += " " + doc.lower()

    # Simple keyword matching for gap detection
    results = {}
    total_expected = 0
    total_covered = 0

    for category, info in knowledge_framework.items():
        cat_result = {
            "category": category,
            "icon": info["icon"],
            "priority": info["priority"],
            "expected": [],
            "covered": 0,
            "total": len(info["expected"]),
        }

        for doc_name in info["expected"]:
            total_expected += 1
            # Check if something similar exists by keyword matching
            keywords = doc_name.lower().replace("(", "").replace(")", "").split()
            # Check against file names and content
            found = False
            matched_file = None

            for existing_file in existing_docs:
                existing_lower = existing_file.lower()
                match_count = sum(1 for kw in keywords if len(kw) > 3 and kw in existing_lower)
                if match_count >= 2 or (len(keywords) <= 2 and match_count >= 1):
                    found = True
                    matched_file = existing_file
                    break

            if not found:
                # Check in document content
                match_count = sum(1 for kw in keywords if len(kw) > 3 and kw in existing_text_corpus)
                if match_count >= 3:
                    found = True
                    matched_file = "(found in content)"

            if found:
                total_covered += 1
                cat_result["covered"] += 1

            cat_result["expected"].append({
                "name": doc_name,
                "status": "covered" if found else "missing",
                "matchedFile": matched_file,
            })

        results[category] = cat_result

    # Overall coverage score
    coverage_score = round((total_covered / total_expected) * 100, 1) if total_expected > 0 else 0

    # Priority recommendations (missing critical items first)
    recommendations = []
    for category, info in results.items():
        priority_order = {"critical": 0, "high": 1, "medium": 2}
        for item in info["expected"]:
            if item["status"] == "missing":
                recommendations.append({
                    "document": item["name"],
                    "category": category,
                    "priority": info["priority"],
                    "sort_key": priority_order.get(info["priority"], 3),
                })

    recommendations.sort(key=lambda x: x["sort_key"])

    return {
        "coverage_score": coverage_score,
        "total_expected": total_expected,
        "total_covered": total_covered,
        "total_gaps": total_expected - total_covered,
        "categories": results,
        "recommendations": recommendations[:15],  # Top 15 most urgent gaps
    }


# ══════════════════════════════════════════
# DEEP LEARNING ANALYSIS
# ══════════════════════════════════════════

@app.get("/dl-analysis")
@app.get("/deep-learning-analysis")
async def deep_learning_analysis(request: Request, threshold: float = None):
    """
    Deep Learning Analysis Engine with dynamic thresholding support.
    """
    try:
        from synapse_api.deep_learning.analysis_engine import run_dl_analysis
        result = run_dl_analysis(custom_threshold=threshold)

        user = _get_user_from_request(request)
        user_email = user["email"] if user else "anonymous"
        log_audit(user_email, "DL_ANALYSIS", json.dumps({
            "documents_analyzed": result.get("documents_analyzed", 0),
            "anomalies_found": result.get("summary", {}).get("anomalies_detected", 0),
            "applied_threshold": result.get("applied_threshold")
        }), request.client.host if request.client else None)

        return result
    except Exception as e:
        print(f"[ERR] Deep Learning Analysis failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"DL Analysis Error: {str(e)}")

class SettingRequest(BaseModel):
    key: str
    value: str

@app.post("/update-settings")
async def update_settings(req: SettingRequest, request: Request):
    """Admin-only endpoint to update system settings (e.g. Risk Threshold)."""
    user = _get_user_from_request(request)
    if not user or user["role"] not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Unauthorized")
    
    from synapse_api.db.settings_db import set_setting
    set_setting(req.key, req.value)
    
    log_audit(user["email"], "SETTINGS_UPDATE", f"Updated {req.key} to {req.value}")
    return {"status": "success", "message": f"Setting {req.key} updated successfully."}



# ══════════════════════════════════════════
# GOOGLE DRIVE INGESTION
# ══════════════════════════════════════════

def background_ingest(folder_id: str, service_account_json: str, role_required: str):
    """Background task to crawl and ingest Drive folder."""
    try:
        sa_path = os.path.join(str(_PROJECT_ROOT), service_account_json)
        if not os.path.exists(sa_path):
            print(f"Error: Credential file {sa_path} not found.")
            return

        ingestor = DriveIngestor(sa_path)
        files = ingestor.crawl_folder(folder_id)

        all_chunks = []
        all_metas = []

        for file in files:
            file_results = ingestor.ingest_file(file, role_required)
            for res in file_results:
                all_chunks.append(res["content"])
                all_metas.append(res["metadata"])

        if all_chunks:
            upsert_document_chunks(all_chunks, all_metas)
            print(f"[OK] Successfully ingested {len(files)} files ({len(all_chunks)} chunks).")
    except Exception as e:
        print(f"[ERR] Ingestion failed: {e}")


@app.post("/ingest-drive")
async def ingest_drive(req: IngestDriveRequest, background_tasks: BackgroundTasks):
    """Trigger Google Drive folder ingestion."""
    background_tasks.add_task(
        background_ingest, req.folder_id, req.service_account_json, req.role_required,
    )
    return {"status": "success", "message": "Drive ingestion started in background."}


@app.post("/send-email")
async def send_email(req: EmailRequest, background_tasks: BackgroundTasks):
    """Stub email endpoint for the UI."""
    background_tasks.add_task(
        print, f"[SynapseOS] Email from {req.user_email} | subject={req.subject}"
    )
    return {"status": "sent"}

