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
from pydantic import BaseModel
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=env_path)

# Internal imports
from db.database import (
    init_database, get_user_by_email, create_user,
    save_pending_document, get_pending_document, update_pending_status,
    get_all_pending_documents, log_audit, get_audit_logs,
)
from auth.jwt_handler import (
    hash_password, verify_password, create_access_token,
    create_conflict_review_token, decode_token, get_current_user_from_token,
)
from rag.drive_ingest import DriveIngestor
from rag.retrieval import retrieve_documents
from db.chroma_client import upsert_document_chunks, get_collection
from cache.gptcache_client import init_gptcache
from services.conflict_detection import check_document_conflicts
from services.email_service import (
    send_conflict_notification, send_upload_result_notification,
    ADMIN_NOTIFICATION_EMAIL,
)

# ── Upload staging and storage ──
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_STAGING_DIR = str(_PROJECT_ROOT / "data" / "uploads_pending")
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
REPORT_DIR = str(_PROJECT_ROOT / "data" / "governance_reports")
os.makedirs(UPLOAD_STAGING_DIR, exist_ok=True)
os.makedirs(STORAGE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

app = FastAPI(title="SynapseOS API", version="2.0.0")

# Mount Static Routes
from fastapi.staticfiles import StaticFiles
app.mount("/reports", StaticFiles(directory=REPORT_DIR), name="reports")

# CORS — Allow all origins for local network/mobile testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Startup ──
@app.on_event("startup")
async def startup_event():
    init_database()
    init_gptcache()

    # Initialize Graph Database (Neo4j or NetworkX fallback)
    from db.graph_db import init_graph_db, sync_graph_from_sources
    init_graph_db()
    try:
        sync_graph_from_sources()
    except Exception as e:
        print(f"[WARN] Graph sync deferred: {e}")

    print("[OK] SynapseOS API v2.0 ready -- Database + Graph initialized.")


# ── Pydantic Models ──
class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    role: str = "employee"
    department: str = "general"

class SearchQuery(BaseModel):
    query: str
    user_role: str = "general"

class IngestDriveRequest(BaseModel):
    folder_id: str
    service_account_json: str = "service_account.json"
    role_required: str = "general"

class EmailRequest(BaseModel):
    user_email: str
    subject: str
    message: str

class SignupRequest(BaseModel):
    email: str
    password: str
    department: str = "general"

class ConflictResolveRequest(BaseModel):
    upload_id: str
    action: str  # "approve" or "reject"
    rejection_reason: str = ""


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


# ══════════════════════════════════════════
# DOCUMENT UPLOAD WITH CONFLICT DETECTION
# ══════════════════════════════════════════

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
    upload_id = str(uuid.uuid4())

    # Save uploaded file to staging
    file_path = os.path.join(UPLOAD_STAGING_DIR, f"{upload_id}_{file.filename}")
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # Extract text using the DriveIngestor's text extraction logic
    from rag.drive_ingest import DriveIngestor, infer_document_type, extract_effective_date
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    # Determine mime type from extension
    ext = os.path.splitext(file.filename)[1].lower()
    mime_map = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain",
    }
    mime_type = mime_map.get(ext)
    if not mime_type:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}. Supported: .pdf, .docx, .txt")

    # Extract text from the saved file
    import io
    text = ""
    is_image = ext in (".png", ".jpg", ".jpeg")
    
    with open(file_path, "rb") as fh:
        file_bytes = io.BytesIO(fh.read())
        if mime_type == "text/plain":
            text = file_bytes.read().decode("utf-8", errors="ignore")
        elif mime_type == "application/pdf":
            import pypdf
            reader = pypdf.PdfReader(file_bytes)
            pages = [p.extract_text() for p in reader.pages if p.extract_text()]
            text = "\n".join(pages)
        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            import docx
            doc = docx.Document(file_bytes)
            text = "\n".join([p.text for p in doc.paragraphs if p.text])
        elif is_image:
            from services.contract_service import extract_text_from_image
            print(f"[AUTO-GOV] Image detected in modular_system: {file.filename}. Triggering Vision OCR.")
            text = extract_text_from_image(file_bytes.getvalue(), file.filename)

    if not text.strip():
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="Could not extract any text from the document.")

    # ── AUTONOMOUS CONTRACT FLOW ──
    from rag.drive_ingest import infer_document_type
    doc_type = infer_document_type(file.filename, text)
    
    print(f"[TRACE] Modular System Processing file: {file.filename}, Type: {doc_type}")
    
    if "contract" in file.filename.lower() or "agreement" in file.filename.lower() or doc_type == "contract":
        print(f"[AUTO-GOV] Autonomous pipeline triggered (Modular System) for: {file.filename}")
        try:
            from services.contract_service import autonomous_contract_review
            gov_result = autonomous_contract_review(file.filename, text, uploader_email)
            if os.path.exists(file_path):
                os.remove(file_path)
            return {
                "status": "autonomous_review_complete",
                "upload_id": gov_result["report_id"],
                "message": f"Autonomous governance complete. Decision: {gov_result['status'].upper()}",
                "decision": gov_result["status"],
                "report_id": gov_result["report_id"],
                "report_pdf": gov_result["report_pdf"]
            }
        except Exception as e:
            print(f"[ERR] Autonomous review failed: {e}")
            # Fall back to standard conflict detection

    # Split into chunks (Optimized for SynapseOS Gold Standard)
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_text(text)

    # Build metadata
    doc_type = infer_document_type(file.filename, text)
    effective_date = extract_effective_date(text)
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    timestamp_resolved = effective_date if effective_date else now_iso

    metadata_template = {
        "document_id": upload_id,
        "file_name": file.filename,
        "drive_link": "",
        "role_required": role_required,
        "last_modified_utc": now_iso,
        "effective_date": effective_date,
        "timestamp_resolved": timestamp_resolved,
        "document_type": doc_type,
    }

    # ── CONFLICT DETECTION ──
    conflict_report = check_document_conflicts(
        new_chunks=chunks,
        new_file_name=file.filename,
        new_metadata=metadata_template,
    )

    # 1. Get current user to check for Admin status
    current_user = _get_user_from_request(request)
    is_admin_upload = current_user and current_user["role"] in ("admin", "super_admin")

    if conflict_report["has_conflict"]:
        if is_admin_upload:
            # Special Case: Admin uploading a conflicting document
            # We record it as 'approved' immediately so it shows up in history as verified.
            save_pending_document(
                upload_id=upload_id,
                file_name=file.filename,
                file_path=file_path,
                uploaded_by=uploader_email,
                conflict_type=conflict_report["conflict_type"],
                conflict_details=json.dumps(conflict_report),
                conflicting_doc_name=conflict_report["conflicting_documents"][0]["existing_file_name"] if conflict_report["conflicting_documents"] else "",
                conflicting_doc_id=conflict_report["conflicting_documents"][0].get("existing_doc_id", "") if conflict_report["conflicting_documents"] else "",
            )
            update_pending_status(upload_id, "approved", current_user["email"])
            
            # Handle supersession immediately
            _mark_superseded(conflict_report, file.filename)
            
            # Fall through to the 'No conflict / Approved' ingestion logic below
            print(f"[FAST] Admin '{current_user['email']}' bypassed conflict review for '{file.filename}'")
        else:
            # Standard User: Save to pending queue for review
            review_token = create_conflict_review_token(upload_id, ADMIN_NOTIFICATION_EMAIL)

            save_pending_document(
                upload_id=upload_id,
                file_name=file.filename,
                file_path=file_path,
                uploaded_by=uploader_email,
                conflict_type=conflict_report["conflict_type"],
                conflict_details=json.dumps(conflict_report),
                conflicting_doc_name=conflict_report["conflicting_documents"][0]["existing_file_name"] if conflict_report["conflicting_documents"] else "",
                conflicting_doc_id=conflict_report["conflicting_documents"][0].get("existing_doc_id", "") if conflict_report["conflicting_documents"] else "",
                review_token=review_token,
            )

            # Send email to admin in background
            background_tasks.add_task(
                send_conflict_notification,
                admin_email=ADMIN_NOTIFICATION_EMAIL,
                upload_id=upload_id,
                review_token=review_token,
                conflict_report=conflict_report,
                uploader_email=uploader_email,
            )

            log_audit(uploader_email, "UPLOAD_CONFLICT", json.dumps({
                "file": file.filename, "conflict_type": conflict_report["conflict_type"],
                "upload_id": upload_id,
            }), request.client.host if request.client else None)

            return {
                "status": "pending_review",
                "upload_id": upload_id,
                "message": "Conflict detected. Document is held for admin review.",
                "conflict": conflict_report,
            }

    # ── INGESTION (No Conflict or Admin Bypass) ──
    # No conflict or Admin Bypass
    prepared_chunks = []
    prepared_metas = []
    for idx, chunk in enumerate(chunks):
        contextual = f"\nDocument: {file.filename}\nDocument Type: {doc_type}\nLast Updated: {timestamp_resolved}\nChunk: {idx + 1}\n\n{chunk}\n"
        meta = {**metadata_template, "chunk_number": idx + 1}
        prepared_chunks.append(contextual)
        prepared_metas.append(meta)

    upsert_document_chunks(prepared_chunks, prepared_metas)

    # ── HYBRID STORAGE MIRROR (Admin Uploads Only) ──
    storage_link = ""
    drive_link = ""
    drive_upload_folder = os.getenv("DRIVE_UPLOAD_FOLDER_ID", "")
    drive_sa_path = os.getenv("DRIVE_SERVICE_ACCOUNT_PATH", "service_account.json")

    if is_admin_upload:
        try:
            # 1. Local Persistence (Enterprise Storage Cluster)
            storage_path = os.path.join(STORAGE_DIR, f"{upload_id}_{file.filename}")
            shutil.copy2(file_path, storage_path)
            storage_link = f"Local Storage: {file.filename}"
            print(f"[MIRROR-LOCAL] '{file.filename}' mirrored to local cluster.")
            log_audit(uploader_email, "STORAGE_MIRROR", json.dumps({
                "file": file.filename, "storage_id": upload_id, "path": storage_path
            }))

            # 2. Cloud Persistence (Google Drive Sync)
            if drive_upload_folder:
                from rag.drive_ingest import DriveUploader
                sa_full_path = os.path.join(str(_PROJECT_ROOT), drive_sa_path)
                
                if os.path.exists(sa_full_path):
                    # Trigger background upload to Drive
                    def _sync_to_drive(fp, fn, folder_id, sa_path):
                        try:
                            uploader = DriveUploader(sa_path)
                            result = uploader.upload_file(fp, fn, folder_id)
                            print(f"[MIRROR-DRIVE] '{fn}' synced to Google Drive.")
                            log_audit(uploader_email, "DRIVE_SYNC", json.dumps({"file": fn, "drive_id": result.get("id")}))
                        except Exception as e:
                            print(f"[WARN] Drive sync failed: {e}")

                    # Since we have a local copy in STORAGE_DIR, we use THAT for the background task
                    background_tasks.add_task(_sync_to_drive, storage_path, file.filename, drive_upload_folder, sa_full_path)
                    drive_link = "Syncing to Cloud..."
        except Exception as e:
            print(f"[WARN] Hybrid mirror setup failed: {e}")

    # Record success even for non-conflict admin uploads in history
    if is_admin_upload and not conflict_report["has_conflict"]:
        save_pending_document(
            upload_id=upload_id,
            file_name=file.filename,
            file_path=file_path,
            uploaded_by=uploader_email,
            conflict_type="none",
            conflict_details=json.dumps(conflict_report)
        )
        update_pending_status(upload_id, "approved", current_user["email"])

    # Clean up staged file
    if os.path.exists(file_path):
        os.remove(file_path)

    log_audit(uploader_email, "UPLOAD_SUCCESS", json.dumps({
        "file": file.filename, "chunks": len(chunks), "is_admin": is_admin_upload,
        "storage_mirrored": bool(storage_link), "drive_synced": bool(drive_link)
    }), request.client.host if request.client else None)

    return {
        "status": "ingested",
        "upload_id": upload_id,
        "message": f"Document ingested. {'Mirrored to Enterprise Storage & Drive.' if drive_link else 'Mirrored to Enterprise Storage.'}" if is_admin_upload else f"Document ingested successfully ({len(chunks)} chunks).",
        "conflict": conflict_report,
        "storage_link": storage_link,
        "drive_link": drive_link,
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
    if not user or user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can resolve conflicts.")

    pending = get_pending_document(body.upload_id)
    if not pending:
        raise HTTPException(status_code=404, detail="Pending document not found.")

    if pending["status"] != "pending_review":
        raise HTTPException(status_code=400, detail=f"Document already {pending['status']}.")

    if body.action == "approve":
        _approve_document(body.upload_id, pending, user["email"])
        return {"status": "approved", "message": f"'{pending['file_name']}' has been approved and ingested."}

    elif body.action == "reject":
        _reject_document(body.upload_id, pending, user["email"], body.rejection_reason)
        return {"status": "rejected", "message": f"'{pending['file_name']}' has been rejected."}

    raise HTTPException(status_code=400, detail="Action must be 'approve' or 'reject'.")


def _approve_document(upload_id: str, pending: dict, admin_email: str):
    """Approve: ingest the pending document and mark old as superseded."""
    from rag.drive_ingest import infer_document_type, extract_effective_date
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


# ══════════════════════════════════════════
# PENDING DOCUMENTS & AUDIT
# ══════════════════════════════════════════

@app.get("/pending-documents")
async def list_pending_documents(request: Request):
    """List all documents for an admin. Shows full history for governance."""
    return {"pending_documents": get_all_pending_documents(include_all=True)}


@app.get("/audit-logs")
async def get_audit_logs(limit: int = 50):
    """Retrieve system audit logs."""
    from db.database import get_audit_logs as fetch_audit_logs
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
    from db.database import fetch_all_users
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
    from db.database import get_connection, get_all_pending_documents, get_audit_logs as fetch_audit_logs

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
    from db.graph_db import query_full_graph, is_using_neo4j
    result = query_full_graph()
    result["backend"] = "neo4j" if is_using_neo4j() else "networkx"
    return result


@app.get("/knowledge-graph/centrality")
async def get_centrality(request: Request):
    """Graph centrality analysis — find the most important documents."""
    from db.graph_db import query_central_documents
    return {"central_documents": query_central_documents(limit=10)}


@app.get("/knowledge-graph/communities")
async def get_communities(request: Request):
    """Graph community detection — find document clusters."""
    from db.graph_db import query_graph_communities
    return {"communities": query_graph_communities()}


@app.get("/knowledge-graph/neighbors/{file_name:path}")
async def get_neighbors(file_name: str, depth: int = 2, request: Request = None):
    """Find all documents within N hops of a document."""
    from synapse_api.db.graph_db import query_document_neighbors
    return {"neighbors": query_document_neighbors(file_name, depth)}


@app.get("/knowledge-graph/path")
async def get_path(doc_a: str, doc_b: str, request: Request = None):
    """Find the shortest path between two documents."""
    from db.graph_db import query_conflict_paths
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

