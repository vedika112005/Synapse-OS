import os
import chromadb
import uuid
import datetime
from pathlib import Path
import sys
import pypdf
import docx
import io

# Neutralize ALL problematic env vars before any imports
PROBLEMATIC_VARS = ["DRIVE_SERVICE_ACCOUNT_PATH", "ADMIN_NOTIFICATION_EMAIL", "GROQ_API_KEY", "NEO4J_PASSWORD"]
for var in PROBLEMATIC_VARS:
    os.environ[var] = ""

def sync_chroma_only():
    print("="*60)
    print("🛠️ SYNAPSE_OS: CHROMA-ONLY RE-INGESTION")
    print("="*60)
    
    root = Path('c:/SynapseOS')
    storage_dir = root / 'data' / 'enterprise_storage'
    chroma_path = str(root / 'data' / 'chroma')
    
    # Initialize Chroma client directly
    client = chromadb.PersistentClient(path=chroma_path)
    collection = client.get_or_create_collection(name="synapse_knowledge")
    
    count = 0
    
    def get_text(f_path):
        ext = f_path.suffix.lower()
        try:
            if ext == ".txt":
                with open(f_path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
            elif ext == ".pdf":
                reader = pypdf.PdfReader(str(f_path))
                return "\n".join([p.extract_text() for p in reader.pages if p.extract_text()])
            elif ext == ".docx":
                doc = docx.Document(str(f_path))
                return "\n".join([p.text for p in doc.paragraphs if p.text])
        except Exception as e:
            print(f"  [ERR] {f_path.name}: {e}")
        return ""

    if storage_dir.exists():
        for f in storage_dir.glob("*"):
            if f.is_file() and f.suffix.lower() in (".pdf", ".docx", ".txt"):
                if f.name.startswith("direct_"): continue
                
                text = get_text(f)
                if not text.strip(): continue
                
                print(f"🔄 Vectorizing: {f.name}")
                
                # Simplified chunking
                chunks = [text[i:i+1000] for i in range(0, len(text), 800)]
                ids = [str(uuid.uuid4()) for _ in chunks]
                mtime = datetime.datetime.fromtimestamp(f.stat().st_mtime).isoformat() + "Z"
                
                metas = [{
                    "file_name": f.name,
                    "role_required": "general",
                    "last_modified_utc": mtime,
                    "document_type": "policy",
                    "chunk_number": i + 1,
                    "superseded": "false"
                } for i in range(len(chunks))]
                
                collection.upsert(ids=ids, documents=chunks, metadatas=metas)
                count += 1
                
    print(f"\n✅ CHROMA SYNCED: {count} documents re-indexed.")
    print("="*60)

if __name__ == "__main__":
    sync_chroma_only()
