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
from app.security.auth import create_jwt_token  # noqa: E402
from app.security.crypto import EnvelopeCryptoService  # noqa: E402


def _auth_headers() -> dict[str, str]:
    tok = create_jwt_token("usr_demo_factum", "merch_default", "ops@factum-merchant.io", "Lead Risk Officer")
    return {"Authorization": f"Bearer {tok}"}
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

    async def _run_tampered():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            res = await client.post(
                "/api/v1/disputes/webhook",
                content=body,
                headers={"X-Arbitrate-Signature": f"t={ts},v1={'0' * 64}"},
            )
            assert res.status_code == 401

    asyncio.run(_run_tampered())


def test_unauthorized_claim_contradicted_by_ip_device_otp_and_usage():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            res = await client.get("/api/v1/disputes/DSP-2026-1001")
            assert res.status_code == 200
            d = res.json()
            assert d["contradiction_score"] >= 85
            assert d["risk_level"] == "HIGH_CONTRADICTION"
            assert d["recommended_action"] == "SUBMIT_REPRESENTMENT"
            assert len(d["agent_trace"]) == 7
            assert d["agent_trace"][3]["node"] == "assess_evidence_sufficiency"
            assert d["agent_trace"][5]["node"] == "verify_grounding"

            trace_res = await client.get("/api/v1/disputes/DSP-2026-1001/trace")
            assert trace_res.status_code == 200
            trace_body = trace_res.json()
            assert trace_body["contradiction_report"]["verdict_leaning"] == "strong_rebuttal"
            assert trace_body["rebuttal_draft"]["grounding_verified"] is True

    asyncio.run(_run())


def test_item_not_received_contradicted_by_delivery_and_usage():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            res = await client.get("/api/v1/disputes/DSP-2026-1002")
            assert res.status_code == 200
            d = res.json()
            assert d["contradiction_score"] >= 80
            assert d["risk_level"] == "HIGH_CONTRADICTION"
            assert d["recommended_action"] == "SUBMIT_REPRESENTMENT"
            rule_ids = {f["rule_id"] for f in d["proof_flags"] if f["contradicts_claim"]}
            assert "RULE_CARRIER_DELIVERY_CONFIRMED" in rule_ids
            assert "RULE_POST_DELIVERY_PRODUCT_USAGE" in rule_ids

    asyncio.run(_run())


def test_sparse_missing_evidence_no_fabricated_facts():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            res = await client.get("/api/v1/disputes/DSP-2026-1003")
            assert res.status_code == 200
            d = res.json()
            assert d["contradiction_score"] < 40
            assert d["risk_level"] == "LOW_CONTRADICTION"
            assert d["recommended_action"] == "ACCEPT_OR_ESCALATE"

            trace_res = await client.get("/api/v1/disputes/DSP-2026-1003/trace")
            assert trace_res.status_code == 200
            trace_body = trace_res.json()
            assert trace_body["contradiction_report"]["verdict_leaning"] == "insufficient_evidence"
            missing = trace_body["contradiction_report"]["missing_signals"]
            assert "missing_otp_or_3ds_log" in missing
            assert "missing_delivery_timestamp" in missing
            assert "missing_post_purchase_usage_logs" in missing
            assert trace_body["rebuttal_draft"]["grounding_verified"] is True
            assert "Evidence Caveat / Missing Signals" in trace_body["rebuttal_draft"]["rebuttal_narrative"]

    asyncio.run(_run())


def test_simulate_auto_seeded_webhook_and_export_packets():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            sim_res = await client.post(
                "/api/v1/simulator/dispute",
                json={
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Buyer claims they did not authorize this purchase.",
                    "claimed_amount": 499.0,
                    "currency": "USD",
                    "auto_seed_order": True,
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


def test_verify_grounding_prunes_unverified_claims():
    from app.agents.nodes import verify_rebuttal_grounding
    from app.schemas.packet import GroundedClaim, RebuttalDraft

    evidence = {
        "telemetry": {"checkout_ip": "73.162.44.19", "device_matches_history": True},
        "authentication": {"otp_verified": True},
        "fulfillment": {},
        "post_purchase_logs": [],
    }
    draft = RebuttalDraft(
        executive_summary="Summary",
        grounded_claims=[
            GroundedClaim(
                claim_text="OTP was verified at checkout.",
                supporting_evidence_keys=["auth.otp_verified"],
                is_verified_fact=True,
            ),
            GroundedClaim(
                claim_text="Package delivered from IP 192.0.2.99 on 2026-01-01.",
                supporting_evidence_keys=["delivery.delivered_at"],
                is_verified_fact=True,
            ),
        ],
        key_contradictions=[
            "OTP was verified at checkout.",
            "Package delivered from IP 192.0.2.99 on 2026-01-01.",
        ],
        rebuttal_narrative="OTP was verified at checkout.\nPackage delivered from IP 192.0.2.99 on 2026-01-01.",
        grounding_verified=True,
    )

    verified, score, pruned = verify_rebuttal_grounding(draft, evidence)
    assert score == 0.5
    assert len(pruned) == 1
    assert len(verified.grounded_claims) == 1
    assert "192.0.2.99" not in verified.rebuttal_narrative
    assert "delivery.delivered_at" in verified.unverified_gaps
    assert verified.grounding_verified is False


def test_rebuttal_generator_manifest_and_abstention():
    from app.schemas.dispute import ContradictionReport, DisputeInput
    from app.services.rebuttal_generator import NOT_AVAILABLE, build_evidence_manifest, generate_rebuttal_draft

    manifest = build_evidence_manifest({"order_id": "ORD-EMPTY", "telemetry": {}, "authentication": {}, "fulfillment": {}})
    assert manifest["telemetry"]["checkout_ip"] == NOT_AVAILABLE
    assert manifest["fulfillment"]["delivered_at"] == NOT_AVAILABLE
    assert manifest["post_purchase_logs"] == NOT_AVAILABLE

    draft, source, note = generate_rebuttal_draft(
        dispute_input=DisputeInput(
            dispute_id="DSP-EMPTY",
            order_id="ORD-EMPTY",
            reason_code="10.4_UNAUTHORIZED",
            claimed_amount=50.0,
            buyer_claim_notes="Unrecognized charge",
        ),
        evidence={"order_id": "ORD-EMPTY", "telemetry": {}, "authentication": {}, "fulfillment": {}},
        contradiction_report=ContradictionReport(
            contradiction_score=0.0,
            verdict_leaning="insufficient_evidence",
            fact_checks=[],
            contradiction_highlights=[],
            missing_signals=["missing_otp_or_3ds_log", "missing_delivery_timestamp"],
        ),
        recommended_action="ACCEPT_OR_ESCALATE",
        proof_flags=[],
    )
    assert source == "deterministic_template"
    assert note is not None
    assert "Cautious Assessment" in draft.executive_summary
    assert draft.grounding_verified is True
    assert "missing_otp_or_3ds_log" in draft.missing_evidence


def test_execute_dispute_arbitration_persists_db_and_packet_record(tmp_path):
    from app.config import get_settings
    from app.db.models import DisputeCase, RepresentmentPacketRecord
    from app.services.arbitration_runner import execute_dispute_arbitration

    settings = get_settings()
    orig_dir = settings.PACKET_STORAGE_DIR
    settings.PACKET_STORAGE_DIR = str(tmp_path)
    db = SessionLocal()
    try:
        dispute = execute_dispute_arbitration("DSP-2026-1001", db)
        assert dispute.status == "packet_ready"
        assert dispute.verdict_leaning == "strong_rebuttal"
        assert len(dispute.agent_trace_json) == 7
        assert dispute.rebuttal_json.get("grounding_verified") is True

        pkt = (
            db.query(RepresentmentPacketRecord)
            .filter(RepresentmentPacketRecord.dispute_id == "DSP-2026-1001")
            .first()
        )
        assert pkt is not None
        assert pkt.packet_id == "PKT-DSP-2026-1001"
        assert Path(pkt.pdf_path).exists()
        assert Path(pkt.pdf_path).read_bytes()[:4] == b"%PDF"
    finally:
        db.close()
        settings.PACKET_STORAGE_DIR = orig_dir


def test_api_v2_routes_idempotency_rerun_and_packet_stream():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            # 1. /api/webhooks/disputes HMAC + idempotency
            payload = json.dumps(
                {
                    "dispute_id": "DSP-WH-IDEM-1",
                    "order_id": "ORD-90412",
                    "gateway_provider": "stripe",
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Cardholder denies purchase.",
                    "claimed_amount": 489.0,
                    "currency": "USD",
                }
            ).encode("utf-8")
            ts = str(int(time.time()))
            sig = compute_webhook_signature(payload, ts)
            headers = {"X-Arbitrate-Signature": f"t={ts},v1={sig}", "X-Idempotency-Key": "idem-key-1"}

            r1 = await client.post("/api/webhooks/disputes", content=payload, headers=headers)
            assert r1.status_code == 201
            assert r1.json()["dispute_id"] == "DSP-WH-IDEM-1"

            # Duplicate webhook with same idempotency key returns existing dispute safely
            r2 = await client.post("/api/webhooks/disputes", content=payload, headers=headers)
            assert r2.status_code in (200, 201)
            assert r2.json()["dispute_id"] == "DSP-WH-IDEM-1"

            # 2. /api/disputes/{id}/re-run and /api/disputes/{id}/packet
            rerun = await client.post("/api/disputes/DSP-WH-IDEM-1/re-run")
            assert rerun.status_code == 200
            assert rerun.json()["status"] == "packet_ready"

            pkt_pdf = await client.get("/api/disputes/DSP-WH-IDEM-1/packet")
            assert pkt_pdf.status_code == 200
            assert pkt_pdf.headers["content-type"] == "application/pdf"
            assert pkt_pdf.content[:4] == b"%PDF"

            pkt_json = await client.get("/api/disputes/DSP-WH-IDEM-1/packet?format=json")
            assert pkt_json.status_code == 200
            assert pkt_json.json()["dispute_id"] == "DSP-WH-IDEM-1"

            # 3. /api/simulator/chargeback
            sim = await client.post(
                "/api/simulator/chargeback",
                json={
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Unauthorized simulator test",
                    "claimed_amount": 499.0,
                    "currency": "USD",
                },
            )
            assert sim.status_code == 201
            assert sim.json()["status"] == "packet_ready"

    asyncio.run(_run())
