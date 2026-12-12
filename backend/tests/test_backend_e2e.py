"""End-to-end backend tests using pytest and httpx.AsyncClient."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_backend_e2e.db"
os.environ["GOOGLE_API_KEY"] = ""

from app.db.models import DisputeCase, RepresentmentPacketRecord  # noqa: E402
from app.db.session import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security.auth import create_jwt_token  # noqa: E402
from app.security.crypto import decrypt_gateway_credentials, encrypt_gateway_credentials  # noqa: E402


def _auth_headers() -> dict[str, str]:
    tok = create_jwt_token("usr_demo_factum", "merch_default", "ops@factum-merchant.io", "Lead Risk Officer")
    return {"Authorization": f"Bearer {tok}"}
from app.security.webhook_auth import compute_webhook_signature  # noqa: E402
from app.services.seed_demo import seed_demo_data  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, run_pipeline=False)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


def test_health_ready_crypto_and_masked_gateway_list():
    raw_secret = "sk_live_super_secret_key_99887766"
    envelope = encrypt_gateway_credentials({"api_key": raw_secret, "webhook_secret": "whsec_secret_1122"})
    assert envelope["alg"] == "AES-256-GCM"
    assert raw_secret not in json.dumps(envelope)
    decrypted = decrypt_gateway_credentials(envelope)
    assert decrypted["api_key"] == raw_secret

    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            health = await client.get("/health")
            assert health.status_code == 200
            assert health.json()["status"] == "healthy"

            ready = await client.get("/ready")
            assert ready.status_code == 200
            assert ready.json()["status"] == "ready"
            assert ready.json()["checks"]["database"] == "ok"

            create_gw = await client.post(
                "/api/gateways",
                json={
                    "name": "E2E Stripe Gateway",
                    "provider": "stripe",
                    "environment": "sandbox",
                    "credentials": {"api_key": raw_secret, "webhook_secret": "whsec_e2e_9911"},
                },
            )
            assert create_gw.status_code == 201

            list_gw = await client.get("/api/gateways")
            assert list_gw.status_code == 200
            body_text = json.dumps(list_gw.json())
            assert raw_secret not in body_text
            assert "whsec_e2e_9911" not in body_text

    asyncio.run(_run())


def test_webhook_hmac_signatures_and_idempotency():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            payload = json.dumps(
                {
                    "dispute_id": "DSP-E2E-WH-1",
                    "order_id": "ORD-90412",
                    "gateway_provider": "stripe",
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Cardholder denies authorizing transaction.",
                    "claimed_amount": 489.0,
                    "currency": "USD",
                }
            ).encode("utf-8")
            ts = str(int(time.time()))

            # Invalid / tampered signature -> HTTP 401
            bad_res = await client.post(
                "/api/webhooks/disputes",
                content=payload,
                headers={"X-Arbitrate-Signature": f"t={ts},v1={'f' * 64}"},
            )
            assert bad_res.status_code == 401

            # Valid signature -> HTTP 201
            valid_sig = compute_webhook_signature(payload, ts)
            headers = {
                "X-Arbitrate-Signature": f"t={ts},v1={valid_sig}",
                "X-Idempotency-Key": "e2e-idem-001",
            }
            ok_res = await client.post("/api/webhooks/disputes", content=payload, headers=headers)
            assert ok_res.status_code == 201
            assert ok_res.json()["dispute_id"] == "DSP-E2E-WH-1"
            assert ok_res.json()["status"] == "packet_ready"

            # Duplicate delivery -> idempotent, single DB record
            dup_res = await client.post("/api/webhooks/disputes", content=payload, headers=headers)
            assert dup_res.status_code in (200, 201)
            assert dup_res.json()["dispute_id"] == "DSP-E2E-WH-1"

            db = SessionLocal()
            try:
                count = db.query(DisputeCase).filter(DisputeCase.dispute_id == "DSP-E2E-WH-1").count()
                assert count == 1
            finally:
                db.close()

    asyncio.run(_run())


def test_simulator_end_to_end_persistence_and_packet_exports():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=_auth_headers()
        ) as client:
            seed_res = await client.post("/api/simulator/seed")
            assert seed_res.status_code == 200

            sim_res = await client.post(
                "/api/simulator/chargeback",
                json={
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Cardholder claims unauthorized purchase.",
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
            assert len(created["agent_trace"]) == 7

            # Verify JSON and PDF packet endpoints
            json_res = await client.get(f"/api/disputes/{dispute_id}/packet?format=json")
            assert json_res.status_code == 200
            assert json_res.json()["dispute_id"] == dispute_id
            assert json_res.json()["packet_id"] == f"PKT-{dispute_id}"

            pdf_res = await client.get(f"/api/disputes/{dispute_id}/packet")
            assert pdf_res.status_code == 200
            assert pdf_res.headers["content-type"] == "application/pdf"
            assert pdf_res.content[:4] == b"%PDF"

            # Verify database persistence
            db = SessionLocal()
            try:
                stored = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
                assert stored is not None
                assert stored.status == "packet_ready"
                pkt = (
                    db.query(RepresentmentPacketRecord)
                    .filter(RepresentmentPacketRecord.dispute_id == dispute_id)
                    .first()
                )
                assert pkt is not None
                assert Path(pkt.pdf_path).exists()
            finally:
                db.close()

    asyncio.run(_run())


def test_kafka_serialization_partition_key_and_dlq_routing():
    from app.messaging.consumer import KafkaDisputeConsumer
    from app.messaging.producer import KafkaEventProducer
    from app.schemas.events import DeadLetterEvent, DisputeEventEnvelope

    class MockBrokerProducer:
        def __init__(self) -> None:
            self.messages = []

        async def start(self) -> None:
            pass

        async def stop(self) -> None:
            pass

        async def send_and_wait(self, topic: str, key: str, value: str) -> None:
            self.messages.append({"topic": topic, "key": key, "value": value})

    async def _run():
        mock_broker = MockBrokerProducer()
        producer = KafkaEventProducer(producer_client=mock_broker)
        consumer = KafkaDisputeConsumer(producer=producer)

        # 1. Serialization + order_id partition key assignment
        env = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-E2E-KAFKA-1",
            payload={"dispute_id": "DSP-E2E-KAFKA-1", "order_id": "ORD-90412"},
        )
        pub = await producer.publish_event("disputes.opened", env)
        assert pub["published"] is True
        assert mock_broker.messages[0]["topic"] == "disputes.opened"
        assert mock_broker.messages[0]["key"] == "ORD-90412"
        assert json.loads(mock_broker.messages[0]["value"])["partition_key"] == "ORD-90412"

        # 2. Malformed payload -> DLQ routing
        dlq_res = await consumer.process_message("{bad-json", source_topic="disputes.opened")
        assert dlq_res["status"] == "dlq"
        assert mock_broker.messages[-1]["topic"] == "disputes.dlq"
        dlq_evt = DeadLetterEvent.model_validate_json(mock_broker.messages[-1]["value"])
        assert dlq_evt.source_topic == "disputes.opened"
        assert dlq_evt.raw_value == "{bad-json"

    asyncio.run(_run())
