"""AES-256-GCM envelope encryption for gateway credentials at rest.

Envelope pattern:
1. A fresh 256-bit Data Encryption Key (DEK) is generated per credential payload.
2. The plaintext JSON credentials are encrypted with the DEK using AES-256-GCM.
3. The DEK is encrypted (wrapped) with the master Key Encryption Key (KEK) using AES-256-GCM.
4. Both wrapped DEK and ciphertext are stored together as a structured envelope.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any, Dict

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings


def _derive_kek(raw_master_key: str) -> bytes:
    """Return a 32-byte Key Encryption Key from base64 or arbitrary passphrase."""
    try:
        decoded = base64.b64decode(raw_master_key, validate=True)
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    return hashlib.sha256(raw_master_key.encode("utf-8")).digest()


class EnvelopeCryptoService:
    """Encrypts and decrypts sensitive gateway credentials using AES-256-GCM."""

    def __init__(self, master_key: str | None = None) -> None:
        settings = get_settings()
        key = master_key or settings.GATEWAY_MASTER_KEY or settings.ENCRYPTION_MASTER_KEY
        self._kek = _derive_kek(key)
        self._kek_cipher = AESGCM(self._kek)

    def encrypt_credentials(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Encrypt a credentials dict into an AES-256-GCM envelope."""
        plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

        dek = os.urandom(32)
        dek_nonce = os.urandom(12)
        data_nonce = os.urandom(12)

        ciphertext = AESGCM(dek).encrypt(data_nonce, plaintext, associated_data=b"gateway_creds:v1")
        wrapped_dek = self._kek_cipher.encrypt(dek_nonce, dek, associated_data=b"dek_wrap:v1")

        return {
            "alg": "AES-256-GCM",
            "key_version": "v1",
            "data_nonce": base64.b64encode(data_nonce).decode("ascii"),
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
            "dek_nonce": base64.b64encode(dek_nonce).decode("ascii"),
            "wrapped_dek": base64.b64encode(wrapped_dek).decode("ascii"),
        }

    def decrypt_credentials(self, envelope: Dict[str, str]) -> Dict[str, Any]:
        """Decrypt an AES-256-GCM envelope back into a credentials dict."""
        dek_nonce = base64.b64decode(envelope["dek_nonce"])
        wrapped_dek = base64.b64decode(envelope["wrapped_dek"])
        data_nonce = base64.b64decode(envelope["data_nonce"])
        ciphertext = base64.b64decode(envelope["ciphertext"])

        dek = self._kek_cipher.decrypt(dek_nonce, wrapped_dek, associated_data=b"dek_wrap:v1")
        plaintext = AESGCM(dek).decrypt(data_nonce, ciphertext, associated_data=b"gateway_creds:v1")
        return json.loads(plaintext.decode("utf-8"))

    @staticmethod
    def mask_credentials(payload: Dict[str, Any]) -> Dict[str, str]:
        """Return redacted preview of credential fields for safe UI display."""
        masked: Dict[str, str] = {}
        for key, value in payload.items():
            s = str(value or "")
            if len(s) <= 6:
                masked[key] = "*" * len(s)
            else:
                masked[key] = f"{s[:4]}...{s[-4:]}"
        return masked


def encrypt_gateway_credentials(payload: Dict[str, Any], master_key: str | None = None) -> Dict[str, str]:
    """Encrypt gateway credentials with AES-256-GCM and a fresh 96-bit random nonce."""
    return EnvelopeCryptoService(master_key=master_key).encrypt_credentials(payload)


def decrypt_gateway_credentials(envelope: Dict[str, str], master_key: str | None = None) -> Dict[str, Any]:
    """Decrypt an AES-256-GCM credential envelope."""
    return EnvelopeCryptoService(master_key=master_key).decrypt_credentials(envelope)
