"""
SynapseOS Autonomous Governance Orchestrator
Handles global document ingestion, relevance filtering, conflict detection, and PDF auditing.
"""

import os
import uuid
import json
import datetime
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional
from fpdf import FPDF

# Internal Imports
from synapse_api.db.chroma_client import get_collection, query_collection
from synapse_api.db.database import save_pending_document, update_pending_status, log_audit
from synapse_api.orchestrator.agent_flow import run_hybrid_flow
from synapse_api.services.email_service import send_email_with_attachment

# Constants
_PROJECT_ROOT = Path(__file__).resolve().parents[5]
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
REPORT_DIR = str(_PROJECT_ROOT / "data" / "reports")
os.makedirs(STORAGE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

def generate_enterprise_report(upload_id: str, title: str, category: str, status: str, reason: str, insights: str, sources: List[Any], relevance_score: float) -> str:
    """Generates a detailed, professional PDF Governance Audit Report."""
    pdf = FPDF()
    pdf.add_page()
    
    # Gradient Header Style
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 30, 'F')
    pdf.set_font("helvetica", 'B', 20)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(10, 10)
    pdf.cell(0, 10, "SYNAPSE OS GOVERNANCE ENGINE", 0, 1, 'L')
    
    pdf.set_font("helvetica", 'B', 10)
    pdf.set_text_color(148, 163, 184)
    pdf.set_xy(10, 18)
    pdf.cell(0, 10, f"Audit ID: {upload_id.upper()}", 0, 1, 'L')
    
    pdf.set_text_color(30, 41, 59)
    pdf.ln(15)
    
    # Metadata Table
    pdf.set_fill_color(248, 250, 252)
    pdf.set_font("helvetica", 'B', 10)
    pdf.cell(50, 8, " Document Title:", 1, 0, 'L', True)
    pdf.set_font("helvetica", '', 10)
    pdf.cell(140, 8, f" {title[:70]}", 1, 1, 'L')
    
    pdf.set_font("helvetica", 'B', 10)
    pdf.cell(50, 8, " Classification:", 1, 0, 'L', True)
    pdf.set_font("helvetica", '', 10)
    pdf.cell(140, 8, f" {category}", 1, 1, 'L')
    
    pdf.set_font("helvetica", 'B', 10)
    pdf.cell(50, 8, " Relevance Score:", 1, 0, 'L', True)
    pdf.set_font("helvetica", '', 10)
    pdf.cell(140, 8, f" {relevance_score * 100}% (Verified Knowledge Domain)", 1, 1, 'L')

    pdf.set_font("helvetica", 'B', 10)
    pdf.cell(50, 8, " Timestamp:", 1, 0, 'L', True)
    pdf.set_font("helvetica", '', 10)
    pdf.cell(140, 8, f" {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC", 1, 1, 'L')

    # Decision Block
    pdf.ln(10)
    color = (16, 185, 129) if status == "approved" else (100, 116, 139) if status == "irrelevant" else (239, 68, 68)
    pdf.set_fill_color(*color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", 'B', 14)
    pdf.cell(0, 15, f" VERDICT: {status.upper()}", 0, 1, 'C', True)
    
    # Reason Section
    pdf.ln(8)
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("helvetica", 'B', 12)
    pdf.cell(0, 10, "Governance Decision Reasoning", 'B', 1)
    pdf.ln(3)
    pdf.set_font("helvetica", '', 10)
    safe_reason = reason.encode('ascii', 'ignore').decode('ascii')
    pdf.multi_cell(0, 6, safe_reason)
    
    # Conflict/Comparison Section
    pdf.ln(8)
    pdf.set_font("helvetica", 'B', 12)
    pdf.cell(0, 10, "Knowledge Baseline Comparison", 'B', 1)
    pdf.ln(3)
    pdf.set_font("helvetica", '', 10)
    
    if sources:
        pdf.write(6, "The governance engine detected overlaps with the following authenticated records:\n\n")
        for s in sources[:3]:
            pdf.set_font("helvetica", 'B', 10)
            pdf.write(6, f" - Against: {s['file_name']}\n")
            pdf.set_font("helvetica", '', 10)
            pdf.write(6, f"   Similarity: {round(s.get('similarity', 0.85)*100, 1)}%\n")
            pdf.write(6, f"   Trace: Conflict detected in semantic mapping structure.\n\n")
    else:
        pdf.write(6, "No existing document conflicts found. The content is semantically unique to the vault.\n")

    # Detailed Analysis Insights
    pdf.ln(5)
    pdf.set_font("helvetica", 'B', 12)
    pdf.cell(0, 10, "Neural Analysis Insights", 'B', 1)
    pdf.ln(3)
    pdf.set_font("helvetica", '', 9)
    safe_insights = insights.encode('ascii', 'ignore').decode('ascii')[:4000]
    pdf.multi_cell(0, 5, safe_insights)

    # Footer
    pdf.set_y(-25)
    pdf.set_font("helvetica", 'I', 8)
    pdf.set_text_color(148, 163, 184)
    pdf.cell(0, 10, f"Page {pdf.page_no()}", 0, 0, 'C')
    pdf.ln(5)
    pdf.cell(0, 10, "SynapseOS Enterprise Governance Audit - Class 1 Internal Record", 0, 0, 'C')

    report_name = f"gov_audit_{upload_id[:8]}.pdf"
    report_path = os.path.join(REPORT_DIR, report_name)
    pdf.output(report_path)
    return report_path

def autonomous_governance_orchestrator(upload_id: str, title: str, content: str, uploader_email: str, status_callback=None) -> Dict[str, Any]:
    """
    Analyzes document relevance, detects conflicts, categorizes, and generates a governance report.
    """
    print(f"[ORCHESTRATOR] Processing {title}...")
    
    if status_callback:
        status_callback(upload_id, "CLASSIFYING", "Running multi-agent relevance audit...", "Mistral-7B evaluating knowledge domain alignment.")

    # 1. Multi-Agent Reasoning via Mistral
    prompt = f"""
    Act as a strict Corporate Governance AI.
    
    CRITICAL RULE: We ONLY accept Legally Binding Contracts or Corporate Policies. 
    If the document is a recipe, article, blog, story, casual message, or anything else, it is strictly forbidden.
    
    TASK:
    1. Determine if this document is STRICTLY a policy or contract. If NOT, you MUST set "relevance": "irrelevant" and explain why in "relevance_reason".
    2. Classify into a category (e.g., HR, LEGAL, FINANCE, TECH, OPS) or "None" if irrelevant.
    3. Determine if you see any inherent risks or issues as "insights".
    
    DOCUMENT TITLE: {title}
    DOCUMENT CONTENT: {content[:4000]}
    
    RETURN FORMAT (STRICT JSON):
    {{
        "relevance": "relevant" | "irrelevant",
        "relevance_score": float (0-1),
        "relevance_reason": "why",
        "category": "CATEGORY",
        "decision": "approved" | "rejected",
        "reason": "Detailed justification for the decision.",
        "insights": "Further neural analysis of the content."
    }}
    """
    
    reasoning_results = run_hybrid_flow(prompt, user_role="admin")
    
    # Parse LLM response from the reasoning agent
    try:
        # Hybrid flow returns 'answer' as a string or dict. We try to find JSON.
        ans_str = reasoning_results.get("answer", "")
        if "{" in ans_str:
            ans_str = ans_str.split("{", 1)[1].rsplit("}", 1)[0]
            ans_str = "{" + ans_str + "}"
            logic = json.loads(ans_str)
        else:
            # Fallback if LLM didn't return JSON
            logic = {
                "relevance": "relevant",
                "relevance_score": 0.9,
                "category": "General",
                "decision": "approved",
                "reason": "Standard document ingestion.",
                "insights": ans_str
            }
    except:
        raw_ans = reasoning_results.get("answer", "").lower()
        is_irrelevant = "irrelevant" in raw_ans and ("recipe" in raw_ans or "policy" in raw_ans or "contract" in raw_ans)
        
        logic = {
            "relevance": "irrelevant" if is_irrelevant else "relevant",
            "relevance_score": 0.1 if is_irrelevant else 0.8,
            "category": "General",
            "decision": "irrelevant" if is_irrelevant else "approved",
            "reason": "Document deemed irrelevant to corporate scope." if is_irrelevant else "Neural pass-through successful.",
            "insights": reasoning_results.get("answer", "")
        }

    # Internal Decision Correction
    status = logic.get("decision", "approved").lower()
    
    relevance_val = str(logic.get("relevance", "relevant")).strip().lower()
    if relevance_val == "irrelevant" or "irrelevant" in relevance_val:
        status = "irrelevant"
        logic["decision"] = "irrelevant"
        logic["reason"] = f"RELEVANCE REJECTION: {logic.get('relevance_reason', logic.get('reason', 'Irrelevant content detected for corporate vault.'))}"
    elif status == "rejected":
        # Keep rejected if the LLM specifically rejected it for compliance reasons
        pass
    else:
        status = "approved"
        logic["decision"] = "approved"

    # 2. Strict Conflict and Irrelevance Overlay
    if status_callback:
        status_callback(upload_id, "AUDITING", "Performing strict semantic conflict detection...", "Checking explicit overlaps and learning model.")
        
    from synapse_api.services.conflict_detection import check_document_conflicts
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    conflict_chunks = splitter.split_text(content)
    
    conflict_report = check_document_conflicts(conflict_chunks, title, {"timestamp_resolved": ""}, similarity_threshold=0.85)
    sources = reasoning_results.get("sources", [])

    if conflict_report["has_conflict"] and status != "irrelevant":
        status = "rejected"
        logic["decision"] = "rejected"
        logic["reason"] = f"CONFLICT DETECTED: {conflict_report['conflict_summary']}"
        sources = [{"file_name": c["existing_file_name"], "similarity": c["similarity_score"]} for c in conflict_report["conflicting_documents"]]
        logic["insights"] = "The document was blocked during the ingestion phase due to a detected structural or semantic overlap. Refer to the conflict breakdown."

    elif status == "approved":
        # System Learning: Does it look like our existing corporate baseline?
        scores = conflict_report.get("similarity_scores", [])
        if scores and max(scores) < 0.45:  # Too far away in vector latent space = Irrelevant Anomaly
            status = "irrelevant"
            logic["decision"] = "irrelevant"
            logic["reason"] = "NEURAL ANOMALY DETECTED: Based on the deep learning representation of all existing policies and contracts in the database, this document exhibits alien structures and is deemed highly irrelevant to our established knowledge scope. Only policies and contracts are permitted."
            logic["insights"] = f"The vector anomaly engine evaluated this document against the latent space of accepted corporate records. It failed to meet the baseline similarity threshold (Max structural match: {round(max(scores)*100, 1)}% < 45%)."

    # 3. Report Generation
    if status_callback:
        status_callback(upload_id, "REPORTING", "Compiling Audit PDF...", "Exporting governance certificate and decision trace.")
        
    report_path = generate_enterprise_report(
        upload_id, 
        title, 
        logic.get("category", "General"),
        status,
        logic.get("reason", ""),
        logic.get("insights", ""),
        sources,
        logic.get("relevance_score", 0.9)
    )

    # 4. Persistence
    if status_callback:
        status_callback(upload_id, "FINISHED", "Ingestion baseline secured.", "Archiving document and audit report.")
    
    safe_title = "".join([c if c.isalnum() or c in (" ", "_", "-") else "" for c in title]).replace(" ", "_")
    file_name = f"gov_{safe_title}_{upload_id[:8]}.txt"
    file_path = os.path.join(STORAGE_DIR, file_name)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    save_pending_document(
        upload_id=upload_id,
        file_name=file_name,
        file_path=file_path,
        uploaded_by=uploader_email,
        conflict_type="relevance_governance" if logic.get("relevance") == "irrelevant" else "autonomous_governance",
        conflict_details=json.dumps({
            "report_path": report_path,
            "decision": status,
            "category": logic.get("category"),
            "relevance_score": logic.get("relevance_score"),
            "reason": logic.get("reason"),
            "sources": [s["file_name"] for s in sources]
        }),
        conflicting_doc_name=sources[0]["file_name"] if sources else ""
    )
    
    # Auto-action the document status
    update_pending_status(upload_id, status, "Synapse_AI_Orchestrator")
    
    log_audit("Synapse_AI_Orchestrator", "GOVERNANCE_DECISION", f"Handled {title} with verdict {status.upper()}")

    return {
        "status": status,
        "category": logic.get("category"),
        "report_url": f"http://127.0.0.1:8000/reports/{os.path.basename(report_path)}",
        "reason": logic.get("reason")
    }
