import os
import sqlite3
import chromadb
import uuid
import datetime
from pathlib import Path
import sys

# Add src to path for internal imports
sys.path.append(str(Path('c:/SynapseOS/apps/api/src')))

# Neutralize Pydantic env
os.environ["DRIVE_SERVICE_ACCOUNT_PATH"] = "service_account.json"
os.environ["STORAGE_DIR"] = "data/enterprise_storage"
os.environ["REPORT_DIR"] = "data/governance_reports"

from synapse_api.db.database import save_pending_document, update_pending_status, init_database
from synapse_api.db.chroma_client import upsert_document_chunks, get_collection
from langchain_text_splitters import RecursiveCharacterTextSplitter
import pypdf
import docx
import io

def recover_data():
    root = Path('c:/SynapseOS')
    storage_dir = root / 'data' / 'enterprise_storage'
    pending_dir = root / 'data' / 'uploads_pending'
    
    init_database()
    
    # Track unique files to avoid duplicates
    processed_files = set()
    
    def process_file_path(file_path):
        fn = file_path.name
        if fn in processed_files or fn.startswith("direct_"): # skip new direct ones for now or avoid dupes
            return
        
        print(f"🔄 Recovering: {fn}")
        
        # 1. Extract text
        ext = file_path.suffix.lower()
        text = ""
        try:
            with open(file_path, "rb") as f:
                content = f.read()
                if ext == ".txt":
                    text = content.decode("utf-8", errors="ignore")
                elif ext == ".pdf":
                    reader = pypdf.PdfReader(io.BytesIO(content))
                    text = "\n".join([p.extract_text() for p in reader.pages if p.extract_text()])
                elif ext == ".docx":
                    doc = docx.Document(io.BytesIO(content))
                    text = "\n".join([p.text for p in doc.paragraphs if p.text])
        except Exception as e:
            print(f"  ⚠️ Text extraction failed for {fn}: {e}")
            return

        if not text.strip():
            return

        # 2. Re-populate SQLite
        upload_id = str(uuid.uuid4())
        mtime = datetime.datetime.fromtimestamp(file_path.stat().st_mtime).isoformat() + "Z"
        
        save_pending_document(
            upload_id=upload_id,
            file_name=fn,
            file_path=str(file_path),
            uploaded_by="system_recovery@synapseos.com",
            conflict_type="none",
            conflict_details="{}"
        )
        update_pending_status(upload_id, "approved", "admin@synapseos.com")
        
        # 3. Re-ingest into Chroma
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = splitter.split_text(text)
        
        prepared_chunks = []
        prepared_metas = []
        for idx, chunk in enumerate(chunks):
            meta = {
                "document_id": upload_id,
                "file_name": fn,
                "drive_link": "",
                "role_required": "general",
                "last_modified_utc": mtime,
                "effective_date": "",
                "timestamp_resolved": mtime,
                "document_type": "policy",
                "chunk_number": idx + 1,
                "superseded": "false"
            }
            contextual = f"\nDocument: {fn}\nChunk: {idx + 1}\n\n{chunk}\n"
            prepared_chunks.append(contextual)
            prepared_metas.append(meta)
            
        upsert_document_chunks(prepared_chunks, prepared_metas)
        processed_files.add(fn)
        print(f"  ✅ {fn} restored.")

    # Walk through storage
    if storage_dir.exists():
        for f in storage_dir.glob("*"):
            if f.is_file():
                process_file_path(f)
                
    # Walk through pending (some original ones might be here)
    if pending_dir.exists():
        for f in pending_dir.glob("*"):
            if f.is_file():
                # Pending files often have uuid prefix, let's try to extract original name
                # format: {uuid}_{filename}
                parts = f.name.split("_", 1)
                clean_name = parts[1] if len(parts) > 1 else f.name
                process_file_path(f)

if __name__ == "__main__":
    recover_data()
