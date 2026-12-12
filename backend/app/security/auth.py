"""JWT authentication, password hashing, and FastAPI tenant-scoping dependencies."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import MerchantUser
from app.db.session import get_db
from app.services.redis_service import store_refresh_jti

bearer_scheme = HTTPBearer(auto_error=False)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${base64.b64encode(salt).decode('ascii')}${base64.b64encode(derived).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        alg, salt_b64, hash_b64 = stored_hash.split("$", 2)
        if alg != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def create_jwt_token(
    subject: str,
    merchant_id: str,
    email: str,
    role: str,
    token_type: str = "access",
    expires_minutes: Optional[int] = None,
) -> str:
    """Create a signed HS256 JWT token."""
    settings = get_settings()
    now = int(time.time())
    ttl_minutes = expires_minutes or (
        settings.JWT_ACCESS_EXPIRE_MINUTES if token_type == "access" else settings.JWT_REFRESH_EXPIRE_MINUTES
    )
    jti = uuid.uuid4().hex
    header = {"alg": "HS256", "typ": "JWT"}
    payload: Dict[str, Any] = {
        "sub": subject,
        "merchant_id": merchant_id,
        "email": email,
        "role": role,
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": now + ttl_minutes * 60,
    }
    if token_type == "refresh":
        store_refresh_jti(jti, ttl_seconds=ttl_minutes * 60)
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_jwt_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    """Decode and validate an HS256 JWT token."""
    settings = get_settings()
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed JWT")
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Invalid JWT signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("type") != expected_type:
            raise ValueError("Invalid token type")
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _resolve_merchant_from_token(token: str, db: Session) -> MerchantUser:
    payload = decode_jwt_token(token, expected_type="access")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(MerchantUser).filter(MerchantUser.id == user_id, MerchantUser.is_active.is_(True)).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated merchant account not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_merchant(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> MerchantUser:
    """FastAPI dependency requiring a valid Bearer JWT and returning the authenticated merchant."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _resolve_merchant_from_token(credentials.credentials, db)
