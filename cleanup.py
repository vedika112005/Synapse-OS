import os
import sys
from pathlib import Path

# Setup paths
sys.path.append(str(Path(__file__).resolve().parent / "apps" / "api" / "src"))
from synapse_api.db.database import get_connection
from synapse_api.db.chroma_client import get_collection

PREFIXES = [
    "01a5a7c6-f216-4cf8-b0cc-d6855fbbe97e_test.txt",
    "e316c89c-9f6c-441a-9acc-bee38e083063_test.txt",
    "contract_contracttxt_ee775778.txt",
    "contract_NeuralStream_Pro_License_v2",
    "direct_Employee_Personal_Device_Usage"
]

def clean():
    # 1. Clean from filesystem
    storage = Path("data/enterprise_storage")
    if storage.exists():
        for f in storage.iterdir():
            if any(f.name.startswith(p) for p in PREFIXES):
                print(f"Deleting file: {f.name}")
                os.remove(f)
                
    report_dir = Path("data/governance_reports")
    if report_dir.exists():
        for f in report_dir.iterdir():
            if "report_d19016b4" in f.name or "report_dc3686de" in f.name or "report_ee775778" in f.name or "report_4b1f1ccf" in f.name or "report_b772f95a" in f.name:
                print(f"Deleting report: {f.name}")
                os.remove(f)

    # 2. Clean from SQLite
    conn = get_connection()
    c = conn.cursor()
    for p in PREFIXES:
        c.execute("DELETE FROM pending_documents WHERE file_name LIKE ?", (p + "%",))
    conn.commit()
    conn.close()
    
    # 3. Clean from ChromaDB (which doesn't support LIKE so we fetch all and delete by ID)
    try:
        col = get_collection()
        all_docs = col.get()
        ids_to_delete = []
        if all_docs and "metadatas" in all_docs and all_docs["metadatas"]:
            for d_id, meta in zip(all_docs["ids"], all_docs["metadatas"]):
                fname = meta.get("file_name", "")
                if any(fname.startswith(p) for p in PREFIXES):
                    ids_to_delete.append(d_id)
        if ids_to_delete:
            print(f"Deleting {len(ids_to_delete)} chunks from ChromaDB")
            col.delete(ids=ids_to_delete)
    except Exception as e:
        print("ChromaDB clean error:", e)
        
clean()
