import os
import sqlite3
import json
import uuid

db_path = 'c:/SynapseOS/data/sqlite/synapse.db'
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

print("Starting Enhanced Forensic Recovery...")

logs = conn.execute("SELECT * FROM audit_logs WHERE event_type='AUTONOMOUS_GOV_FINAL'").fetchall()
recovered_auton = 0
for l in logs:
    try:
        details = json.loads(l['details'])
        if details.get('status') == 'rejected':
            uid = details.get('upload_id') or str(uuid.uuid4())
            fname = details.get('file_name') or details.get('title') or "unknown_rejected.pdf"
            uploaded_by = details.get('uploaded_by', 'autonomous_audit@synapseos.com')
            reason = details.get('rejection_reason') or details.get('reason') or "Automated policy conflict detected during neural induction."
            
            conn.execute('''
                INSERT OR IGNORE INTO pending_documents 
                (upload_id, file_name, file_path, uploaded_by, status, rejection_reason, created_at, reviewed_by, reviewed_at) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (uid, fname, '', uploaded_by, 'rejected', reason, l['timestamp'], 'AI_GOV_AGENT', l['timestamp']))
            recovered_auton += 1
    except Exception as e:
        print(f"Error recovering log {l['id']}: {e}")

conn.commit()
conn.close()

print(f"Enhanced Recovery Complete!")
print(f"- Recovered Rejections: {recovered_auton}")
