import os
import sys
import uuid
import datetime
from pathlib import Path

# Add src to path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT / "apps" / "api" / "src"))

from synapse_api.db.database import init_database, save_pending_document, get_connection
from synapse_api.rag.drive_ingest import DriveIngestor, infer_document_type
from synapse_api.db.chroma_client import upsert_document_chunks

def sync_all_local_docs():
    print(f"[{datetime.datetime.now()}] Starting Global Knowledge Sync...")
    init_database()
    
    # Target directory for enterprise storage
    storage_dir = PROJECT_ROOT / "data" / "enterprise_storage"
    if not os.path.exists(storage_dir):
        print(f"Creating storage dir at {storage_dir}")
        os.makedirs(storage_dir, exist_ok=True)
        
    ingestor = DriveIngestor(service_account_path="") # We skip GDrive credentials for local sync
    
    files = []
    for root, _, filenames in os.walk(storage_dir):
        for filename in filenames:
            if filename.lower().endswith(('.pdf', '.docx', '.txt')):
                files.append(os.path.join(root, filename))
                
    print(f"Found {len(files)} documents in enterprise storage.")
    
    all_chunks = []
    conn = get_connection()
    
    for file_path in files:
        filename = os.path.basename(file_path)
        print(f"Processing: {filename}")
        
        # Check if already in DB (Simplified check by filename)
        cursor = conn.execute("SELECT id FROM pending_documents WHERE file_name = ?", (filename,))
        if cursor.fetchone():
            print(f" - {filename} already indexed. Skipping.")
            continue
            
        with open(file_path, "rb") as f:
            text = ""
            ext = os.path.splitext(filename)[1].lower()
            if ext == ".txt":
                text = f.read().decode("utf-8", errors="ignore")
            elif ext == ".pdf":
                import pypdf
                reader = pypdf.PdfReader(f)
                text = "\n".join([p.extract_text() for p in reader.pages if p.extract_text()])
            elif ext == ".docx":
                import docx
                doc = docx.Document(f)
                text = "\n".join([p.text for p in doc.paragraphs if p.text])
                
        if not text.strip():
            continue
            
        doc_type = infer_document_type(filename, text)
        
        # Ingest into ChromaDB via DriveIngestor's logic (stubbing metadata)
        file_id = str(uuid.uuid4())
        mock_metadata = {
            "id": file_id,
            "name": filename,
            "mimeType": f"application/{ext[1:]}",
            "modifiedTime": datetime.datetime.now().isoformat() + "Z",
            "webViewLink": f"file:///{file_path}"
        }
        
        chunks = ingestor.ingest_file(mock_metadata)
        all_chunks.extend(chunks)
        
        # Save to SQLite as 'approved' historical doc
        conn.execute("""
            INSERT OR IGNORE INTO pending_documents 
            (upload_id, file_name, file_path, uploaded_by, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (file_id, filename, str(file_path), "system_init", "approved", datetime.datetime.now().isoformat()))
        
    if all_chunks:
        print(f"Storing {len(all_chunks)} chunks from new documents...")
        documents = [c["content"] for c in all_chunks]
        metadatas = [c["metadata"] for c in all_chunks]
        upsert_document_chunks(documents, metadatas)
        
    conn.commit()
    conn.close()
    print(f"[{datetime.datetime.now()}] Global Sync Complete.")

if __name__ == "__main__":
    sync_all_local_docs()
