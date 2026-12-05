"""End-to-end tests for Arbitrate AI security, contradiction engine, LangGraph workflow, and API."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

import httpx
import pytest

# Ensure backend/ is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_arbitrate_ai.db"
os.environ["GOOGLE_API_KEY"] = ""

from app.db.session import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security.crypto import EnvelopeCryptoService  # noqa: E402
from app.security.webhook_auth import compute_webhook_signature, verify_webhook_signature  # noqa: E402
from app.services.seed_demo import seed_demo_data  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, run_pipeline=True)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


def test_envelope_crypto_roundtrip():
    crypto = EnvelopeCryptoService("test-master-key-32-bytes-minimum!!")
    secret_creds = {"api_key": "sk_live_9876543210abcdef", "webhook_secret": "whsec_abcdef123456"}
    envelope = crypto.encrypt_credentials(secret_creds)

    assert envelope["alg"] == "AES-256-GCM"
    assert "ciphertext" in envelope and "wrapped_dek" in envelope
    assert "sk_live_9876543210abcdef" not in json.dumps(envelope)

    decrypted = crypto.decrypt_credentials(envelope)
    assert decrypted == secret_creds


def test_webhook_hmac_verification():
    body = b'{"dispute_id":"DSP-1","order_id":"ORD-1"}'
    ts = str(int(time.time()))
    sig = compute_webhook_signature(body, ts)
    assert verify_webhook_signature(body, f"t={ts},v1={sig}") is True


def test_seeded_disputes_and_contradiction_scores():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            res = await client.get("/api/v1/disputes")
            assert res.status_code == 200
            disputes = {d["dispute_id"]: d for d in res.json()}

            # Friendly fraud: unauthorized claim contradicted by home IP + device + 3DS/OTP + post-purchase usage
            d_unauth = disputes["DSP-2026-1001"]
            assert d_unauth["contradiction_score"] >= 85
            assert d_unauth["risk_level"] == "HIGH_CONTRADICTION"
            assert d_unauth["recommended_action"] == "SUBMIT_REPRESENTMENT"
            assert len(d_unauth["agent_trace"]) == 5

            # Friendly fraud: item not received contradicted by signed courier POD + GPS + post-delivery telemetry
            d_inr = disputes["DSP-2026-1002"]
            assert d_inr["contradiction_score"] >= 80
            assert d_inr["risk_level"] == "HIGH_CONTRADICTION"

            # Genuine/high-risk order: VPN IP, unknown device, no OTP/3DS, not delivered
            d_legit = disputes["DSP-2026-1003"]
            assert d_legit["contradiction_score"] < 40
            assert d_legit["risk_level"] == "LOW_CONTRADICTION"

    asyncio.run(_run())


def test_simulate_webhook_and_export_packets():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            sim_res = await client.post(
                "/api/v1/simulator/dispute",
                json={
                    "order_id": "ORD-90412",
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Buyer claims they did not authorize this purchase.",
                    "claimed_amount": 489.0,
                    "currency": "USD",
                },
            )
            assert sim_res.status_code == 201
            created = sim_res.json()
            dispute_id = created["dispute_id"]
            assert created["status"] == "packet_ready"
            assert created["contradiction_score"] >= 85

            json_res = await client.get(f"/api/v1/disputes/{dispute_id}/packet/json")
            assert json_res.status_code == 200
            assert json_res.json()["dispute_id"] == dispute_id

            pdf_res = await client.get(f"/api/v1/disputes/{dispute_id}/packet/pdf")
            assert pdf_res.status_code == 200
            assert pdf_res.headers["content-type"] == "application/pdf"
            assert pdf_res.content[:4] == b"%PDF"

    asyncio.run(_run())
