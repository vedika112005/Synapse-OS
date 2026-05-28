import sqlite3
import json

db_path = 'c:/SynapseOS/data/sqlite/synapse.db'
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

print("Detailed Status Report:")
rows = conn.execute("SELECT status, count(*) as count FROM pending_documents GROUP BY status").fetchall()
for r in rows:
    print(f"Status: {r['status']}, Count: {r['count']}")

print("\nRejected Documents List:")
rejected = conn.execute("SELECT upload_id, file_name, status FROM pending_documents WHERE status='rejected'").fetchall()
for r in rejected:
    print(f"- {r['file_name']} ({r['upload_id']})")
conn.close()
