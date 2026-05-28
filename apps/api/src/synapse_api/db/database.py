"""
SynapseOS Database Configuration — SQLite with SQLAlchemy
Stores: Users, Pending Documents, Audit Logs, Conflict Reports
"""

import os
import sqlite3
import json
import datetime
from pathlib import Path

# Project root → data/sqlite/synapse.db
_PROJECT_ROOT = Path(__file__).resolve().parents[5]
DB_PATH = str(_PROJECT_ROOT / "data" / "sqlite" / "synapse.db")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


def get_connection():
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    """Create all tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()

    # ── Users Table ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            department TEXT DEFAULT 'general',
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # ── Pending Documents Table (Conflict Queue) ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            upload_id TEXT UNIQUE NOT NULL,
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            uploaded_by TEXT NOT NULL,
            status TEXT DEFAULT 'pending_review',
            conflict_type TEXT,
            conflict_details TEXT,
            conflicting_doc_name TEXT,
            conflicting_doc_id TEXT,
            review_token TEXT,
            reviewed_by TEXT,
            reviewed_at TEXT,
            rejection_reason TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # ── Audit Logs Table ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT DEFAULT (datetime('now')),
            user_email TEXT,
            event_type TEXT NOT NULL,
            details TEXT,
            ip_address TEXT
        )
    """)

    # ── Seed the default admin user (password: admin123) ──
    import bcrypt
    admin_hash = bcrypt.hashpw("admin123".encode(), bcrypt.gensalt()).decode()
    cursor.execute("""
        INSERT OR IGNORE INTO users (email, password_hash, role, department)
        VALUES (?, ?, 'super_admin', 'all')
    """, ("admin@synapseos.com", admin_hash))

    # Seed a demo employee
    emp_hash = bcrypt.hashpw("employee123".encode(), bcrypt.gensalt()).decode()
    cursor.execute("""
        INSERT OR IGNORE INTO users (email, password_hash, role, department)
        VALUES (?, ?, 'employee', 'general')
    """, ("employee@synapseos.com", emp_hash))

    conn.commit()
    conn.close()


# ── CRUD Helpers ──

def get_user_by_email(email: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE email = ? AND is_active = 1", (email,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_user(email: str, password_hash: str, role: str = "employee", department: str = "general"):
    conn = get_connection()
    conn.execute(
        "INSERT INTO users (email, password_hash, role, department) VALUES (?, ?, ?, ?)",
        (email, password_hash, role, department)
    )
    conn.commit()
    conn.close()


def save_pending_document(upload_id: str, file_name: str, file_path: str,
                          uploaded_by: str, conflict_type: str = None,
                          conflict_details: str = None, conflicting_doc_name: str = None,
                          conflicting_doc_id: str = None, review_token: str = None):
    conn = get_connection()
    conn.execute("""
        INSERT INTO pending_documents
        (upload_id, file_name, file_path, uploaded_by, conflict_type,
         conflict_details, conflicting_doc_name, conflicting_doc_id, review_token)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (upload_id, file_name, file_path, uploaded_by, conflict_type,
          conflict_details, conflicting_doc_name, conflicting_doc_id, review_token))
    conn.commit()
    conn.close()


def get_pending_document(upload_id: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM pending_documents WHERE upload_id = ?", (upload_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_pending_status(upload_id: str, status: str, reviewed_by: str = None, rejection_reason: str = None):
    conn = get_connection()
    conn.execute("""
        UPDATE pending_documents
        SET status = ?, reviewed_by = ?, reviewed_at = datetime('now'), rejection_reason = ?
        WHERE upload_id = ?
    """, (status, reviewed_by, rejection_reason, upload_id))
    conn.commit()
    conn.close()


def get_all_pending_documents(include_all: bool = False):
    """Retrieve documents in the queue. If include_all=True, returns full history."""
    conn = get_connection()
    if include_all:
        rows = conn.execute("SELECT * FROM pending_documents ORDER BY created_at DESC").fetchall()
    else:
        rows = conn.execute("SELECT * FROM pending_documents WHERE status = 'pending_review' ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_audit(user_email: str, event_type: str, details: str = None, ip_address: str = None):
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_logs (user_email, event_type, details, ip_address) VALUES (?, ?, ?, ?)",
        (user_email, event_type, details, ip_address)
    )
    conn.commit()
    conn.close()


def get_audit_logs(limit: int = 50):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def fetch_all_users():
    """Retrieve all users. Admin only."""
    conn = get_connection()
    rows = conn.execute("SELECT email, role, department, created_at FROM users ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]
