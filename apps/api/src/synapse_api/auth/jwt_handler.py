"""
SynapseOS JWT Authentication Handler
- Creates and verifies JWT tokens
- Password hashing with bcrypt
- Role-based token payload
"""

import os
import datetime
from typing import Optional, Dict, Any

import jwt
import bcrypt

# Secret key for JWT signing — in production, use a strong random secret from env
JWT_SECRET = os.getenv("JWT_SECRET", "synapseos-secret-key-change-in-production-2026")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
CONFLICT_TOKEN_EXPIRE_HOURS = 72


def hash_password(password: str) -> str:
    """Hash a password with bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(email: str, role: str, department: str = "general") -> str:
    """Create a JWT access token for authenticated users."""
    payload = {
        "sub": email,
        "role": role,
        "department": department,
        "type": "access",
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_conflict_review_token(upload_id: str, admin_email: str) -> str:
    """Create a JWT token for conflict approval/rejection via email link."""
    payload = {
        "upload_id": upload_id,
        "admin_email": admin_email,
        "type": "conflict_review",
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=CONFLICT_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT token. Returns payload or None if invalid."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM], options={"verify_exp": False})
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_current_user_from_token(token: str) -> Optional[Dict[str, Any]]:
    """Extract user info from an access token."""
    payload = decode_token(token)
    if payload and payload.get("type") == "access":
        return {
            "email": payload["sub"],
            "role": payload["role"],
            "department": payload.get("department", "general"),
        }
    return None
