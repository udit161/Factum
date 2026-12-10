"""HMAC-SHA256 webhook signature creation and verification."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Tuple

from fastapi import Header, HTTPException, Request, status

from app.config import get_settings


def compute_webhook_signature(raw_body: bytes, timestamp: str, secret: str | None = None) -> str:
    """Compute hex HMAC-SHA256 signature over `<timestamp>.<raw_body>`."""
    signing_secret = (secret or get_settings().WEBHOOK_HMAC_SECRET).encode("utf-8")
    signed_payload = f"{timestamp}.".encode("utf-8") + raw_body
    return hmac.new(signing_secret, signed_payload, hashlib.sha256).hexdigest()


def parse_signature_header(header_value: str) -> Tuple[str, str]:
    """Parse header formatted as `t=<unix_ts>,v1=<hex_sig>`."""
    parts = {}
    for segment in header_value.split(","):
        if "=" in segment:
            k, v = segment.strip().split("=", 1)
            parts[k.strip()] = v.strip()
    if "t" not in parts or "v1" not in parts:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed X-Arbitrate-Signature header (expected t=...,v1=...)",
        )
    return parts["t"], parts["v1"]


def verify_webhook_signature(
    raw_body: bytes,
    signature_header: str | None,
    secret: str | None = None,
    tolerance_seconds: int = 300,
) -> bool:
    """Verify HMAC-SHA256 signature with replay-window check."""
    if not signature_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Arbitrate-Signature header",
        )

    timestamp, provided_sig = parse_signature_header(signature_header)
    try:
        ts_int = int(timestamp)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid signature timestamp",
        ) from exc

    if abs(int(time.time()) - ts_int) > tolerance_seconds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature timestamp outside replay tolerance",
        )

    expected_sig = compute_webhook_signature(raw_body, timestamp, secret=secret)
    if not hmac.compare_digest(expected_sig, provided_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook HMAC signature",
        )
    return True


async def require_webhook_signature(
    request: Request,
    x_arbitrate_signature: str | None = Header(default=None, alias="X-Arbitrate-Signature"),
) -> bytes:
    """FastAPI dependency validating HMAC-SHA256 webhook signature and returning raw body."""
    raw_body = await request.body()
    verify_webhook_signature(raw_body, x_arbitrate_signature)
    return raw_body
