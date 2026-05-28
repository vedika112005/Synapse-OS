import sqlite3
import json

db_path = 'c:/SynapseOS/data/sqlite/synapse.db'
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

print("Inspecting AUTONOMOUS_GOV_FINAL logs...")
logs = conn.execute("SELECT * FROM audit_logs WHERE event_type='AUTONOMOUS_GOV_FINAL'").fetchall()
for i, l in enumerate(logs):
    try:
        details = json.loads(l['details'])
        print(f"Log {i}: Status={details.get('status')}, File={details.get('file_name')}, ID={details.get('upload_id')}")
    except Exception as e:
        print(f"Log {i}: Error parsing JSON: {e}")
conn.close()
