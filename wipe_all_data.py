import os
import sys
import shutil
from pathlib import Path

# Setup paths
sys.path.append(str(Path(__file__).resolve().parent / "apps" / "api" / "src"))

def wipe():
    print("--- 🧹 SynapseOS Total System Wipe ---")
    
    # 1. Clean Filesystem
    storage_dirs = ["data/enterprise_storage", "data/governance_reports", "data/uploads_pending"]
    for sd in storage_dirs:
        dir_path = Path(sd)
        if dir_path.exists():
            print(f"Emptying {sd}...")
            for f in dir_path.iterdir():
                try: 
                    if f.is_file(): os.remove(f)
                    elif f.is_dir(): shutil.rmtree(f)
                except Exception as e:
                    print(f"Error deleting {f}: {e}")

    # 2. Clean SQLite
    from synapse_api.db.database import get_connection
    print("Clearing SQLite Database...")
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM pending_documents")
        c.execute("DELETE FROM audit_logs")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"SQLite error: {e}")

    # 3. Clean ChromaDB
    from synapse_api.db.chroma_client import get_collection
    print("Clearing Vector Database...")
    try:
        col = get_collection()
        all_docs = col.get()
        if all_docs and "ids" in all_docs and all_docs["ids"]:
            print(f"Deleting {len(all_docs['ids'])} chunks from ChromaDB...")
            col.delete(ids=all_docs["ids"])
    except Exception as e:
        print(f"ChromaDB error: {e}")

    print("--- ✨ System is now 100% Clean and ready for current documents ---")

if __name__ == "__main__":
    wipe()
