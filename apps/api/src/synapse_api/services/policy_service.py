"""
SynapseOS Policy Service
Handles LLM-based policy verification, risk analysis, department classification,
suggestions, and direct publishing of policies.
"""

import os
import uuid
import json
import datetime
import requests
from pathlib import Path
from typing import Dict, Any, List

# Internal Imports
from synapse_api.db.chroma_client import get_collection, upsert_document_chunks
from synapse_api.db.database import save_pending_document, update_pending_status, log_audit
from synapse_api.services.conflict_detection import check_document_conflicts
from synapse_api.deep_learning.analysis_engine import run_targeted_dl_analysis
from fpdf import FPDF

# Security Notice: External AI constants removed for privacy compliance.

_PROJECT_ROOT = Path(__file__).resolve().parents[5]
STORAGE_DIR = str(_PROJECT_ROOT / "data" / "enterprise_storage")
os.makedirs(STORAGE_DIR, exist_ok=True)

def verify_proposed_policy(title: str, content: str, role_required: str = "general") -> Dict[str, Any]:
    """
    Verifies a proposed policy by running similarity search in ChromaDB,
    assessing risks, determining department, and generating suggestions.
    """
    collection = get_collection()
    
    # 1. Similarity Check in Vector DB
    similar_docs_context = ""
    conflicting_docs_raw = []
    
    if collection.count() > 0:
        # Check against first part of proposed content
        results = collection.query(
            query_texts=[content[:1000]],
            n_results=3,
            include=["documents", "metadatas", "distances"]
        )
        
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        
        for idx, (doc, meta, distance) in enumerate(zip(documents, metadatas, distances)):
            similarity = max(0, 1 - (distance / 2))
            if similarity >= 0.70: # lower threshold for verification warnings
                existing_file = meta.get("file_name", "Unknown")
                conflicting_docs_raw.append({
                    "file_name": existing_file,
                    "content": doc,
                    "similarity": similarity
                })
                similar_docs_context += f"\n--- EXISTING POLICY {idx+1} ({existing_file}) ---\n"
                similar_docs_context += f"Content: {doc[:500]}...\n"
                similar_docs_context += f"Last Modified: {meta.get('timestamp_resolved', 'Unknown')}\n"

    # 2. Invoke Groq API for analysis
    GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

    prompt = f"""
    You are the SynapseOS Policy Director. Analyze this NEW policy drafting and detect conflicts/risks.

    PROPOSED POLICY:
    {title} - {content}

    EXISTING CONTEXT:
    {similar_docs_context if similar_docs_context else "None"}

    Return ONLY JSON:
    {{
        "department": "Department",
        "category_reasoning": "Reasoning",
        "risks": [{{ "risk_level": "high", "description": "desc", "mitigation": "mit" }}],
        "conflicts": [{{ "existing_file_name": "file", "conflict_type": "TYPE", "analysis": "analysis" }}],
        "suggestions": ["S1", "S2"]
    }}
    """

    # LOCAL OLLAMA INTEGRATION
    payload = {
        "model": "mistral:latest",
        "messages": [
            {"role": "system", "content": "You are a precise corporate policy auditor."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "stream": False
    }

    try:
        # Using OpenAI-compatible Ollama endpoint
        response = requests.post(
            "http://localhost:11434/v1/chat/completions",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        result = response.json()
        content_str = result['choices'][0]['message']['content']
        
        # Handle potential markdown wrappers
        if "```json" in content_str:
            content_str = content_str.split("```json")[1].split("```")[0].strip()
        elif "```" in content_str:
            content_str = content_str.split("```")[1].strip()

        analysis = json.loads(content_str)
        
        # Merge vector similarity database conflicts into LLM conflicts if they match
        # (This ensures the UI gets filenames and similarity scores)
        llm_conflicts = analysis.get("conflicts", [])
        final_conflicts = []
        for l_conf in llm_conflicts:
            if l_conf.get("conflict_type") == "NO_CONFLICT":
                continue
            
            # Match with vector db similar docs to pull in metadata
            matched_vector_doc = next((v for v in conflicting_docs_raw if v["file_name"] == l_conf.get("existing_file_name")), None)
            if matched_vector_doc:
                l_conf["similarity_score"] = matched_vector_doc["similarity"]
                l_conf["existing_content_preview"] = matched_vector_doc["content"][:300]
            else:
                l_conf["similarity_score"] = 0.85
                l_conf["existing_content_preview"] = ""
            final_conflicts.append(l_conf)
            
        analysis["conflicts"] = final_conflicts
        return analysis
        
    except Exception as e:
        print(f"❌ Policy Verification Failed: {e}")
        return {
            "department": "General",
            "category_reasoning": f"Analysis failed: {str(e)}",
            "risks": [{"risk_level": "medium", "description": "LLM verification encountered an error.", "mitigation": "Please try again later."}],
            "conflicts": [],
            "suggestions": []
        }

def save_direct_policy(
    title: str,
    content: str,
    department: str,
    role_required: str,
    reviewer_email: str
) -> Dict[str, Any]:
    """
    Ingests the drafted policy text, saves it to the enterprise storage vault,
    chunks it, checks for conflicts in ChromaDB, indexes it, and stores the status in SQLite.
    """
    upload_id = str(uuid.uuid4())
    safe_title = "".join([c if c.isalnum() or c in (" ", "_", "-") else "" for c in title]).replace(" ", "_")
    
    txt_file_name = f"direct_{safe_title}_{upload_id[:8]}.txt"
    txt_file_path = os.path.join(STORAGE_DIR, txt_file_name)
    
    file_name = f"direct_{safe_title}_{upload_id[:8]}.pdf"
    file_path = os.path.join(STORAGE_DIR, file_name)

    # 1. Save backup text file to storage
    with open(txt_file_path, "w", encoding="utf-8") as f:
        f.write(f"Title: {title}\nDepartment: {department}\nRole: {role_required}\nDate: {datetime.date.today().isoformat()}\n\n{content}")

    # 2. Chunk using LangChain
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_text(content)

    # 3. Setup metadata
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    effective_date = datetime.date.today().isoformat()
    
    metadata_template = {
        "document_id": upload_id,
        "file_name": file_name,
        "pdf_name": file_name,
        "drive_link": "",
        "role_required": role_required,
        "last_modified_utc": now_iso,
        "effective_date": effective_date,
        "timestamp_resolved": effective_date,
        "document_type": "policy",
    }

    # 4. Generate PDF version
    pdf_name = f"direct_{safe_title}_{upload_id[:8]}.pdf"
    pdf_path = os.path.join(STORAGE_DIR, pdf_name)
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        
        safe_title_pdf = title.encode('latin-1', 'replace').decode('latin-1')
        safe_content_pdf = content.encode('latin-1', 'replace').decode('latin-1')
        
        # Use simple ln arguments for FPDF compatibility without deprecation warnings
        pdf.cell(190, 10, txt=safe_title_pdf, ln=1, align="C")
        pdf.set_font("Arial", size=10)
        pdf.cell(190, 10, txt=f"Department: {department} | Effective Date: {effective_date}", ln=1, align="C")
        pdf.ln(10)
        pdf.multi_cell(190, 8, txt=safe_content_pdf)
        pdf.output(pdf_path)
        print(f"[PDF] Generated: {pdf_path}")
    except Exception as e:
        print(f"[WARN] PDF generation failed: {e}")



    # 5. Run Targeted DL Analysis
    dl_results = run_targeted_dl_analysis(content)
    metadata_template["dl_analysis"] = json.dumps(dl_results)
    print(f"[DL] Targeted analysis complete for {file_name}")

    # 6. Check for conflicts
    conflict_report = check_document_conflicts(
        new_chunks=chunks,
        new_file_name=file_name,
        new_metadata=metadata_template
    )

    # 5. Handle direct ingestion (Auto-approval bypass because admin published it)
    prepared_chunks = []
    prepared_metas = []
    for idx, chunk in enumerate(chunks):
        contextual = f"\nDocument: {file_name}\nDocument Type: policy\nLast Updated: {effective_date}\nChunk: {idx + 1}\n\n{chunk}\n"
        meta = {**metadata_template, "chunk_number": idx + 1, "superseded": "false"}
        prepared_chunks.append(contextual)
        prepared_metas.append(meta)

    # Upsert chunks into ChromaDB
    upsert_document_chunks(prepared_chunks, prepared_metas)

    # Mark conflicting documents as superseded
    if conflict_report["has_conflict"]:
        # Inline supersession logic
        try:
            collection = get_collection()
            for conflict in conflict_report.get("conflicting_documents", []):
                old_file = conflict.get("existing_file_name", "")
                if old_file:
                    results = collection.get(where={"file_name": old_file}, include=["metadatas"])
                    if results and results.get("ids"):
                        updated_metas = []
                        for meta in results["metadatas"]:
                            meta["superseded"] = "true"
                            meta["superseded_by"] = file_name
                            updated_metas.append(meta)
                        collection.update(ids=results["ids"], metadatas=updated_metas)
                        print(f"[SUPERSEDE] Direct policy superseded {old_file}")
        except Exception as e:
            print(f"[WARN] Failed to mark superseded: {e}")

    # 6. Save entry in SQLite as approved
    save_pending_document(
        upload_id=upload_id,
        file_name=file_name,
        file_path=file_path,
        uploaded_by=reviewer_email,
        conflict_type=conflict_report["conflict_type"] if conflict_report["has_conflict"] else "none",
        conflict_details=json.dumps(conflict_report),
        conflicting_doc_name=conflict_report["conflicting_documents"][0]["existing_file_name"] if conflict_report["conflicting_documents"] else "",
        conflicting_doc_id=conflict_report["conflicting_documents"][0].get("existing_doc_id", "") if conflict_report["conflicting_documents"] else ""
    )
    update_pending_status(upload_id, "approved", reviewer_email)

    # 7. Audit Logging
    log_audit(reviewer_email, "DIRECT_POLICY_PUBLISHED", json.dumps({
        "title": title, "file_name": file_name, "department": department, "role": role_required
    }))

    return {
        "status": "published",
        "upload_id": upload_id,
        "file_name": file_name,
        "pdf_name": metadata_template["pdf_name"],
        "dl_analysis": dl_results,
        "message": "Policy successfully verified, published and ingested into the knowledge base.",
        "conflict": conflict_report
    }
