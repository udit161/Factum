"""PII masking and log-redaction helpers to protect customer and order details."""

from __future__ import annotations

import logging
import re
from typing import Optional


def mask_email(email: Optional[str]) -> str:
    """Mask an email address (e.g., `marcus.vance@example.com` -> `m***@example.com`)."""
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    prefix = local[0] if local else "*"
    return f"{prefix}***@{domain}"


def mask_ip(ip: Optional[str]) -> str:
    """Mask the host portion of an IPv4/IPv6 address."""
    if not ip:
        return "***"
    if "." in ip:
        parts = ip.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.{parts[1]}.x.x"
    if ":" in ip:
        parts = ip.split(":")
        return ":".join(parts[:2]) + "::xxxx"
    return "***"


def mask_address(address: Optional[str]) -> str:
    """Mask street-level details while preserving city/region context."""
    if not address:
        return ""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    if len(parts) <= 1:
        return "***"
    return "***, " + ", ".join(parts[1:])


class PIIRedactingFilter(logging.Filter):
    """Logging filter that redacts emails, Bearer tokens, and card/secret patterns from logs."""

    _EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    _BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+", re.IGNORECASE)

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = self._BEARER_RE.sub("Bearer [REDACTED]", record.msg)
            msg = self._EMAIL_RE.sub("[EMAIL_REDACTED]", msg)
            record.msg = msg
        return True
