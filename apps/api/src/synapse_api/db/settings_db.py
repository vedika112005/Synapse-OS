import sqlite3
import os
from pathlib import Path

# Use the same DB path as main application
DB_PATH = Path("c:/SynapseOS/data/sqlite/synapse.db")

def get_connection():
    os.makedirs(DB_PATH.parent, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_settings():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS system_settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Seed default threshold if not exists
    conn.execute("INSERT OR IGNORE INTO system_settings (key, value) VALUES ('risk_threshold', '0.45')")
    conn.commit()
    conn.close()

def get_setting(key: str, default: str = None) -> str:
    conn = get_connection()
    row = conn.execute("SELECT value FROM system_settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default

def set_setting(key: str, value: str):
    conn = get_connection()
    conn.execute("INSERT OR REPLACE INTO system_settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)", (key, str(value)))
    conn.commit()
    conn.close()

# Initialize on import
init_settings()
