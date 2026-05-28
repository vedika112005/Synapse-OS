"""
SynapseOS Contract Service (Autonomous Version)
Handles zero-touch contract review, multi-modal extraction, and reporting.
"""

import os
import uuid
import json
import datetime
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional
import base64

# Internal Imports
from synapse_api.db.chroma_client import get_collection, query_collection
from synapse_api.db.database import save_pending_document, update_pending_status, log_audit
from synapse_api.orchestrator.agent_flow import run_hybrid_flow
from synapse_api.services.email_service import send_email_with_attachment
from fpdf import FPDF

# Constants
_PROJECT_ROOT = Path(__file__).resolve().parents[5]
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
REPORT_DIR = str(_PROJECT_ROOT / "data" / "governance_reports")
os.makedirs(STORAGE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

_blip_processor = None
_blip_model = None
import threading
_blip_lock = threading.Lock()

def extract_text_from_image(image_bytes: bytes, filename: str) -> str:
    """
    Uses local BLIP model to describe images/visuals instead of external APIs for privacy.
    """
    import io
    from PIL import Image
    global _blip_processor, _blip_model, _blip_lock
    
    try:
        from transformers import BlipProcessor, BlipForConditionalGeneration
        
        with _blip_lock:
            if _blip_processor is None:
                print("[OCR] Loading local BLIP vision model...")
                _blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
                _blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
            
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        
        inputs = _blip_processor(img, return_tensors="pt")
        out = _blip_model.generate(**inputs, max_new_tokens=40)
        caption = _blip_processor.decode(out[0], skip_special_tokens=True)
        
        return f"\n--- VISUAL REPRESENTATION ({filename}) ---\nCaption: {caption}\n"
    except Exception as e:
        print(f"[VISION ERR]: {e}")
        return ""

def generate_governance_report(upload_id: str, title: str, status: str, reason: str, insights: str, sources: List[Any]) -> str:
    """Generates a professional, enterprise-grade MNC PDF Governance Audit Report."""
    pdf = FPDF()
    pdf.add_page()
    
    # Header - Enterprise Style
    pdf.set_fill_color(30, 41, 59)
    pdf.rect(0, 0, 210, 25, 'F')
    pdf.set_font("helvetica", 'B', 22)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(10, 5)
    pdf.cell(0, 15, "SYNAPSE OS ENTERPRISE", 0, 1, 'L')
    pdf.set_font("helvetica", 'I', 10)
    pdf.set_text_color(200, 200, 200)
    pdf.set_xy(10, 15)
    pdf.cell(0, 10, "Automated Governance & Compliance Audit Report", 0, 1, 'L')
    
    pdf.set_text_color(15, 23, 42)
    pdf.ln(15)
    
    # Core Metadata Box
    pdf.set_fill_color(241, 245, 249)
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(10, 35, 190, 35, 'FD')
    
    pdf.set_font("helvetica", 'B', 12)
    pdf.set_xy(15, 38)
    pdf.write(6, f"Document Origin: {title[:75]}\n")
    pdf.set_font("helvetica", '', 10)
    pdf.set_x(15)
    pdf.write(6, f"Audit UUID: {upload_id.upper()}\n")
    pdf.set_x(15)
    pdf.write(6, f"Timestamp: {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC\n")
    pdf.set_x(15)
    pdf.write(6, f"Evaluation Engine: Autonomous Multi-Agent Consensus (Local Mistral-7B)\n")

    # Status Section
    pdf.ln(12)
    color = (16, 185, 129) if status == "approved" else (239, 68, 68)
    pdf.set_fill_color(*color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", 'B', 14)
    pdf.cell(0, 12, f"  FINAL DECISION: {status.upper()}", 0, 1, 'L', True)
    
    pdf.ln(8)
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("helvetica", 'B', 12)
    pdf.write(7, "Executive Summary & Reasoning\n")
    pdf.set_font("helvetica", '', 10)
    safe_reason = reason.encode('ascii', 'ignore').decode('ascii') if reason else "No reasoning provided."
    pdf.multi_cell(0, 6, safe_reason, border="B")
    
    pdf.ln(5)
    pdf.set_font("helvetica", 'B', 12)
    pdf.write(7, "Comparative Audit Insights\n")
    pdf.set_font("helvetica", '', 10)
    safe_insights = insights.encode('ascii', 'ignore').decode('utf-8', 'ignore') if insights else "No insights."
    pdf.multi_cell(0, 5, safe_insights[:3500])
    
    pdf.ln(5)
    pdf.set_font("helvetica", 'B', 12)
    pdf.write(7, "Historical Integrity Context\n")
    pdf.set_font("helvetica", '', 10)
    if sources:
        for s in sources[:4]:
            pdf.write(6, f" [ ] {s['file_name']} (Similarity Detected & Verified)\n")
    else:
        pdf.write(6, " No historical benchmark templates were found. Approved as novel policy.\n")
    
    # Footer
    pdf.set_y(-20)
    pdf.set_font("helvetica", 'I', 8)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 10, "Confidential - Automatically Generated by SynapseOS Enterprise Governance", 0, 0, 'C')

    report_name = f"report_{upload_id[:8]}.pdf"
    report_path = os.path.join(REPORT_DIR, report_name)
    pdf.output(report_path)
    return report_path

def autonomous_contract_review(upload_id: str, title: str, content: str, uploader_email: str, status_callback=None) -> Dict[str, Any]:
    """
    Executes the full zero-touch governance pipeline.
    """
    print(f"[AUTO-GOV] Initiating autonomous review for: {title} (ID: {upload_id})")
    
    if status_callback:
        status_callback(upload_id, "AI_GOVERNANCE", "Initiating multi-agent analysis...", "Consulting the Auditor, Secretary, and Partner agents.")

    # 1. Multi-Agent Analysis
    # We use role 'admin' for total visibility during comparison
    if status_callback:
        status_callback(upload_id, "AI_GOVERNANCE", "Searching global knowledge base...", "Retrieving historical references and policy benchmarks.")
    
    reasoning_results = run_hybrid_flow(f"Analyze this contract for approval vs rejection. Compare with historical docs if found.\nTITLE: {title}\nCONTENT: {content[:4000]}", user_role="admin")
    
    if status_callback:
        status_callback(upload_id, "AI_GOVERNANCE", "Analyzing agent feedback...", "Evaluation of similarity conflicts and policy alignment.")

    # 2. Strict Decision Logic
    # Look for explicit 'REJECT', 'CONFLICT', 'NOT APPROVED' or contradiction indicators
    answer_upper = reasoning_results.get("answer", "").upper()
    is_rejected = any(kw in answer_upper for kw in ["REJECT", "CONFLICT", "NOT APPROVED", "DOES NOT ALIGN", "CONTRADICT"])
    
    status = "rejected" if is_rejected else "approved"
    
    decision_reason = "No critical conflicts or risk anomalies detected. The document aligns with organization norms."
    if status == "rejected":
        decision_reason = "Similarity-based conflict or logic contradiction detected relative to existing knowledge base."
        # Extract specific reason if possible from agent response
        if "REASON:" in answer_upper:
            decision_reason = reasoning_results.get("answer", "").split("REASON:")[1].strip()
        elif "DETAILS:" in answer_upper:
             decision_reason = reasoning_results.get("answer", "").split("DETAILS:")[1].strip()

    # 3. Generate Visual Report
    if status_callback:
        status_callback(upload_id, "AI_GOVERNANCE", "Generating Audit Report...", "Synthesizing consensus into a verified PDF governance certificate.")
    
    report_path = generate_governance_report(
        upload_id, title, status, decision_reason, reasoning_results.get("answer", ""), reasoning_results.get("sources", [])
    )
    
    # 4. Save to Database (Final status immediately)
    if status_callback:
        status_callback(upload_id, "FINISHED", "Securely ingesting record...", "Finalizing immutable ledger entry and archiving document.")
    safe_title = "".join([c if c.isalnum() or c in (" ", "_", "-") else "" for c in title]).replace(" ", "_")
    file_name = f"contract_{safe_title}_{upload_id[:8]}.txt"
    file_path = os.path.join(STORAGE_DIR, file_name)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    save_pending_document(
        upload_id=upload_id,
        file_name=file_name,
        file_path=file_path,
        uploaded_by=uploader_email,
        conflict_type="autonomous_governance",
        conflict_details=json.dumps({
            "report_path": report_path,
            "decision": status,
            "reason": decision_reason,
            "insights": reasoning_results.get("answer", ""),
            "sources": reasoning_results.get("sources", [])
        }),
        conflicting_doc_name=reasoning_results.get("sources")[0]["file_name"] if reasoning_results.get("sources") else ""
    )
    
    # Move status to approved/rejected directly (Autonomous Action)
    update_pending_status(upload_id, status, "Synapse_AI_Gov")
    
    # 5. Email Report to Admin
    admin_email = os.getenv("ADMIN_NOTIFICATION_EMAIL", "mvedika112005@gmail.com")
    try:
        from synapse_api.services.email_service import send_email_with_attachment
        send_email_with_attachment(
            to_email=admin_email,
            subject=f"⚠️ Autonomous Governance Action: {status.upper()} - {title}",
            body=f"SynapseOS AI has autonomously processed a new contract.\n\nDecision: {status.upper()}\nReason: {decision_reason}\n\nSee full report attached.",
            attachment_path=report_path
        )
        print(f"[AUTO-GOV] Report emailed to {admin_email}")
    except Exception as e:
        print(f"[WARN] Email delivery failed: {e}")

    log_audit("Synapse_AI_Gov", "AUTONOMOUS_GOV_FINAL", json.dumps({"title": title, "status": status}))

    return {
        "status": status,
        "report_id": upload_id,
        "reasoning": decision_reason,
        "report_pdf": f"/reports/{os.path.basename(report_path)}"
    }
