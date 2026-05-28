"""
SynapseOS Contract Service (Autonomous Version)
Handles zero-touch contract review, multi-modal extraction, and reporting.
Integrated into modular_system.
"""

import os
import uuid
import json
import datetime
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional
import base64

# Internal Imports (Aligned with modular_system structure)
from db.chroma_client import get_collection, query_collection
from db.database import save_pending_document, update_pending_status, log_audit
from orchestrator.agent_flow import run_hybrid_flow
from services.email_service import send_email_with_attachment
from fpdf import FPDF

# Constants
# Parents[3] of modular_system/api/services/contract_service.py is SynapseOS
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
REPORT_DIR = str(_PROJECT_ROOT / "data" / "governance_reports")
os.makedirs(STORAGE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

def extract_text_from_image(image_bytes: bytes, filename: str) -> str:
    """Uses Groq Vision LLM to extract text from image documents."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "[ERR] GROQ_API_KEY missing for Vision OCR"
    
    encoded_image = base64.b64encode(image_bytes).decode('utf-8')
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "llama-3.2-11b-vision-preview",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract all text from this contract document accurately. Maintain the structure of clauses and signatures."},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded_image}"}}
                ]
            }
        ],
        "temperature": 0.1
    }
    
    try:
        response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
        return response.json()['choices'][0]['message']['content']
    except Exception as e:
        return f"[ERR] Vision OCR Failed: {str(e)}"

def generate_governance_report(upload_id: str, title: str, status: str, reason: str, insights: str, sources: List[Any]) -> str:
    """Generates a professional PDF Governance Audit Report."""
    pdf = FPDF()
    pdf.add_page()
    
    # Header
    pdf.set_font("Arial", 'B', 20)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 15, "SynapseOS", 0, 1, 'C')
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, "Autonomous Governance Audit Report", 0, 1, 'C')
    
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(40, 10, "Report ID:", 0, 0)
    pdf.set_font("Arial", '', 12)
    pdf.cell(0, 10, upload_id, 0, 1)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(40, 10, "Date:", 0, 0)
    pdf.set_font("Arial", '', 12)
    pdf.cell(0, 10, datetime.date.today().isoformat(), 0, 1)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(40, 10, "Document:", 0, 0)
    pdf.set_font("Arial", '', 12)
    pdf.cell(0, 10, title, 0, 1)
    
    pdf.ln(5)
    
    # Decision Status
    color = (16, 185, 129) if status == "approved" else (239, 68, 68)
    pdf.set_fill_color(*color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 15, f"STATUS: {status.upper()}", 0, 1, 'C', True)
    
    pdf.ln(10)
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Arial", 'B', 12)
    pdf.multi_cell(0, 10, "Governance Decision Reasoning:")
    pdf.set_font("Arial", '', 11)
    pdf.multi_cell(0, 7, reason)
    
    pdf.ln(5)
    pdf.set_font("Arial", 'B', 12)
    pdf.multi_cell(0, 10, "Comparative Insights & Observations:")
    pdf.set_font("Arial", '', 11)
    # Sanitize insights for fpdf (remove non-latin chars if any)
    pdf.multi_cell(0, 7, insights.encode('latin-1', 'replace').decode('latin-1'))
    
    pdf.ln(5)
    pdf.set_font("Arial", 'B', 12)
    pdf.multi_cell(0, 10, "Historical Reference Context:")
    pdf.set_font("Arial", '', 11)
    if sources:
        for s in sources[:3]:
            pdf.multi_cell(0, 7, f"- {s.get('file_name', 'Unknown Document')} (Similarity Detected)")
    else:
        pdf.multi_cell(0, 7, "No historical references found. Decision based on internal policy standards.")
    
    report_name = f"report_{upload_id[:8]}.pdf"
    report_path = os.path.join(REPORT_DIR, report_name)
    pdf.output(report_path)
    return report_path

def autonomous_contract_review(title: str, content: str, uploader_email: str) -> Dict[str, Any]:
    """
    Executes the full zero-touch governance pipeline.
    """
    upload_id = str(uuid.uuid4())
    print(f"[AUTO-GOV] Initiating autonomous review for: {title} (ID: {upload_id})")
    
    # 1. Multi-Agent Analysis
    reasoning_results = run_hybrid_flow(f"Analyze this contract for approval vs rejection. Compare with historical docs if found.\nTITLE: {title}\nCONTENT: {content[:4000]}", user_role="admin")
    
    # 2. Decision Logic
    is_rejected = "REJECT" in reasoning_results.get("answer", "").upper() or "CONFLICT" in reasoning_results.get("answer", "").upper()
    status = "rejected" if is_rejected else "approved"
    
    decision_reason = "No critical conflicts or risk anomalies detected. Contract aligns with organization's historical standards."
    if status == "rejected":
        decision_reason = "Conflict or unauthorized variation detected relative to existing historical references."
        if "REASON:" in reasoning_results.get("answer", ""):
            decision_reason = reasoning_results.get("answer", "").split("REASON:")[1].strip()

    # 3. Generate Visual Report
    report_path = generate_governance_report(
        upload_id, title, status, decision_reason, reasoning_results.get("answer", ""), reasoning_results.get("sources", [])
    )
    
    # 4. Save to Database (Final status immediately)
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
        })
    )
    
    # Move status to approved/rejected directly (Autonomous Action)
    update_pending_status(upload_id, status, "Synapse_AI_Gov")
    
    # 5. Email Report to Admin
    admin_email = os.getenv("ADMIN_NOTIFICATION_EMAIL", "mvedika112005@gmail.com")
    try:
        from services.email_service import send_email_with_attachment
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
