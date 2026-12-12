"""Merchant authentication routes: register, login, refresh, and current profile."""

from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import MerchantUser
from app.db.session import get_db
from app.security.auth import (
    create_jwt_token,
    decode_jwt_token,
    get_current_merchant,
    hash_password,
    verify_password,
)
from app.services.redis_service import (
    check_sliding_window_rate_limit,
    enforce_rate_limit,
    is_refresh_jti_active,
    revoke_refresh_jti,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=6, max_length=128)
    merchant_name: str = Field(..., min_length=2, max_length=160)
    merchant_id: str | None = Field(default=None, max_length=64)
    role: str = Field(default="Merchant Arbitrator", max_length=64)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class MerchantUserRead(BaseModel):
    id: str
    email: str
    merchant_id: str
    merchant_name: str
    role: str
    is_active: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: MerchantUserRead


def _build_token_response(user: MerchantUser) -> TokenResponse:
    settings = get_settings()
    access = create_jwt_token(user.id, user.merchant_id, user.email, user.role, token_type="access")
    refresh = create_jwt_token(user.id, user.merchant_id, user.email, user.role, token_type="refresh")
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_EXPIRE_MINUTES * 60,
        user=MerchantUserRead.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_merchant(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(request, "auth_register", limit=20, window_seconds=60)
    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid email address")
    if len(payload.password) < 8 or not re.search(r"[A-Za-z]", payload.password) or not re.search(r"\d", payload.password):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters and include both letters and numbers",
        )

    if db.query(MerchantUser).filter(MerchantUser.email == normalized_email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    merchant_id = (payload.merchant_id or f"MRC-{uuid.uuid4().hex[:6].upper()}").strip()
    user = MerchantUser(
        id=f"usr_{uuid.uuid4().hex[:12]}",
        email=normalized_email,
        merchant_id=merchant_id,
        merchant_name=payload.merchant_name.strip(),
        role=payload.role.strip() or "Merchant Arbitrator",
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_token_response(user)


@router.post("/login", response_model=TokenResponse)
def login_merchant(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(request, "auth_login", limit=20, window_seconds=60)
    normalized_email = payload.email.strip().lower()
    allowed_email, _ = check_sliding_window_rate_limit(f"auth_login_email:{normalized_email}", limit=10, window_seconds=60)
    if not allowed_email:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts for this account. Try again shortly.",
        )

    user = db.query(MerchantUser).filter(MerchantUser.email == normalized_email).first()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return _build_token_response(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    claims = decode_jwt_token(payload.refresh_token, expected_type="refresh")
    jti = str(claims.get("jti", ""))
    if not jti or not is_refresh_jti_active(jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked or rotated")
    user = db.query(MerchantUser).filter(MerchantUser.id == claims.get("sub"), MerchantUser.is_active.is_(True)).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Merchant account not found")
    revoke_refresh_jti(jti)
    return _build_token_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_merchant(payload: RefreshRequest):
    claims = decode_jwt_token(payload.refresh_token, expected_type="refresh")
    jti = str(claims.get("jti", ""))
    if jti:
        revoke_refresh_jti(jti)


@router.get("/me", response_model=MerchantUserRead)
def get_me(current_user: MerchantUser = Depends(get_current_merchant)):
    return MerchantUserRead.model_validate(current_user)
