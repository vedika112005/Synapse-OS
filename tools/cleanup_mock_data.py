import os
import sqlite3
import chromadb
from pathlib import Path

def clear_system_data():
    root = Path('c:/SynapseOS')
    
    # 1. Clear SQLite
    db_path = str(root / 'data' / 'sqlite' / 'synapse.db')
    if os.path.exists(db_path):
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM pending_documents")
        conn.commit()
        conn.close()
        print("✅ SQLite pending_documents cleared.")
    
    # 2. Clear ChromaDB
    chroma_path = str(root / 'data' / 'chroma')
    if os.path.exists(chroma_path):
        client = chromadb.PersistentClient(path=chroma_path)
        try:
            client.delete_collection("synapse_knowledge")
            print("✅ Chroma collection deleted.")
        except Exception as e:
            print(f"⚠️ Chroma collection already absent or error: {e}")
            
    # 3. Clear Enterprise Storage
    storage_dir = str(root / 'data' / 'enterprise_storage')
    if os.path.exists(storage_dir):
        count = 0
        for f in os.listdir(storage_dir):
            if f.startswith("contract_"):
                os.remove(os.path.join(storage_dir, f))
                count += 1
        print(f"✅ Enterprise storage cleared ({count} files removed).")

if __name__ == "__main__":
    clear_system_data()
