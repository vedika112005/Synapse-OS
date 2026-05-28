import sqlite3
import json

db_path = 'c:/SynapseOS/data/sqlite/synapse.db'
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

print("Checking JSON keys for Log 377...")
r = conn.execute("SELECT * FROM audit_logs WHERE id=377").fetchone()
if r:
    details = json.loads(r['details'])
    print(f"Keys: {list(details.keys())}")
    print(f"Content: {details}")
conn.close()
