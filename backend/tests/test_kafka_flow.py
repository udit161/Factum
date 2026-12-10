"""Unit and integration tests for Kafka event streaming, partitioning, consumer, and DLQ."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_kafka_flow.db"
os.environ["GOOGLE_API_KEY"] = ""

from app.config import get_settings  # noqa: E402
from app.db.session import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.messaging.consumer import KafkaDisputeConsumer  # noqa: E402
from app.messaging.producer import KafkaEventProducer  # noqa: E402
from app.schemas.dispute import ContradictionReport, DisputeInput  # noqa: E402
from app.schemas.events import DeadLetterEvent, DisputeEventEnvelope  # noqa: E402
from app.schemas.packet import RebuttalDraft, RepresentmentPacket  # noqa: E402
from app.services.seed_demo import seed_demo_data  # noqa: E402


class FakeAIOKafkaProducer:
    """In-memory mock of AIOKafkaProducer recording topic, key, and value."""

    def __init__(self) -> None:
        self.sent: List[Dict[str, Any]] = []

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def send_and_wait(self, topic: str, key: str, value: str) -> None:
        self.sent.append({"topic": topic, "key": key, "value": value})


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


def test_event_envelope_partition_key_defaults_to_order_id():
    env = DisputeEventEnvelope(
        event_type="disputes.opened",
        order_id="ORD-90412",
        dispute_id="DSP-100",
        payload={"dispute_id": "DSP-100", "order_id": "ORD-90412"},
    )
    assert env.partition_key == "ORD-90412"
    raw = env.model_dump_json()
    restored = DisputeEventEnvelope.model_validate_json(raw)
    assert restored.order_id == "ORD-90412"
    assert restored.event_id.startswith("evt_")


def test_producer_publishes_with_order_id_key_and_noop_when_disabled():
    async def _run():
        # 1. No-op when KAFKA_ENABLED=False and no client injected
        noop_producer = KafkaEventProducer()
        env = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-200",
        )
        res_noop = await noop_producer.publish_event("disputes.opened", env)
        assert res_noop["published"] is False
        assert res_noop["status"] == "skipped_disabled"
        assert res_noop["partition_key"] == "ORD-90412"

        # 2. Mocked client records topic, order_id key, and serialized JSON
        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        res_ok = await producer.publish_event("disputes.opened", env)
        assert res_ok["published"] is True
        assert len(fake_client.sent) == 1
        assert fake_client.sent[0]["topic"] == "disputes.opened"
        assert fake_client.sent[0]["key"] == "ORD-90412"
        assert json.loads(fake_client.sent[0]["value"])["dispute_id"] == "DSP-200"

    asyncio.run(_run())


def test_consumer_skips_duplicate_idempotency_key():
    async def _run():
        from app.db.models import DisputeCase

        db = SessionLocal()
        try:
            db.add(
                DisputeCase(
                    dispute_id="DSP-DUP-1",
                    idempotency_key="idem_DSP-DUP-1",
                    order_id="ORD-90412",
                    gateway_provider="mock",
                    reason_code="10.4_UNAUTHORIZED",
                    reason_category="unauthorized",
                    buyer_claim="Duplicate delivery test",
                    claimed_amount=489.0,
                    currency="USD",
                    status="packet_ready",
                )
            )
            db.commit()
        finally:
            db.close()

        calls = 0

        def should_not_run(_: DisputeInput):
            nonlocal calls
            calls += 1
            return {}

        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        consumer = KafkaDisputeConsumer(producer=producer, agent_runner=should_not_run)

        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-DUP-1",
            payload={
                "dispute_id": "DSP-DUP-1",
                "idempotency_key": "idem_DSP-DUP-1",
                "order_id": "ORD-90412",
                "gateway_name": "mock",
                "reason_code": "10.4_UNAUTHORIZED",
                "claimed_amount": 489.0,
                "currency": "USD",
                "buyer_claim_notes": "Duplicate delivery test",
            },
        )
        result = await consumer.process_message(event.model_dump_json())
        assert result["status"] == "skipped_duplicate"
        assert calls == 0
        assert len(fake_client.sent) == 0

    asyncio.run(_run())


def test_consumer_processes_event_and_emits_downstream_topics():
    async def _run():
        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)

        def fake_agent(dispute_input: DisputeInput) -> Dict[str, Any]:
            report = ContradictionReport(
                contradiction_score=0.92,
                verdict_leaning="strong_rebuttal",
                fact_checks=[],
                contradiction_highlights=["OTP verified"],
                missing_signals=[],
            )
            draft = RebuttalDraft(
                executive_summary="Strong rebuttal",
                rebuttal_narrative="Grounded rebuttal",
                grounding_score=1.0,
                grounding_verified=True,
            )
            packet = RepresentmentPacket(
                packet_id=f"PKT-{dispute_input.dispute_id}",
                dispute_id=dispute_input.dispute_id,
                order_id=dispute_input.order_id,
                generated_at="2026-12-06T00:00:00Z",
                contradiction_report=report,
                rebuttal_draft=draft,
                evidence_timeline=[],
                json_manifest={},
                pdf_path_or_url=f"/api/v1/disputes/{dispute_input.dispute_id}/packet/pdf",
            )
            return {
                "evidence": {"evidence_sources": {"found": ["order_payment_record"], "missing": []}},
                "contradiction_report": report,
                "rebuttal_draft": draft,
                "representment_packet": packet,
            }

        consumer = KafkaDisputeConsumer(producer=producer, agent_runner=fake_agent)
        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-300",
            payload={
                "dispute_id": "DSP-300",
                "order_id": "ORD-90412",
                "gateway_name": "stripe",
                "reason_code": "10.4_UNAUTHORIZED",
                "claimed_amount": 489.0,
                "currency": "USD",
                "buyer_claim_notes": "Unauthorized claim",
            },
        )
        result = await consumer.process_message(event.model_dump_json())
        assert result["status"] == "processed"
        assert len(fake_client.sent) == 2
        assert fake_client.sent[0]["topic"] == "evidence.collected"
        assert fake_client.sent[0]["key"] == "ORD-90412"
        assert fake_client.sent[1]["topic"] == "rebuttals.drafted"
        assert fake_client.sent[1]["key"] == "ORD-90412"
        assert json.loads(fake_client.sent[1]["value"])["payload"]["packet_id"] == "PKT-DSP-300"

    asyncio.run(_run())


def test_consumer_skips_duplicate_idempotency_key():
    async def _run():
        from app.db.models import DisputeCase

        db = SessionLocal()
        try:
            db.add(
                DisputeCase(
                    dispute_id="DSP-DUP-1",
                    idempotency_key="idem_DSP-DUP-1",
                    order_id="ORD-90412",
                    gateway_provider="mock",
                    reason_code="10.4_UNAUTHORIZED",
                    reason_category="unauthorized",
                    buyer_claim="Duplicate delivery test",
                    claimed_amount=489.0,
                    currency="USD",
                    status="packet_ready",
                )
            )
            db.commit()
        finally:
            db.close()

        calls = 0

        def should_not_run(_: DisputeInput):
            nonlocal calls
            calls += 1
            return {}

        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        consumer = KafkaDisputeConsumer(producer=producer, agent_runner=should_not_run)

        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-DUP-1",
            payload={
                "dispute_id": "DSP-DUP-1",
                "idempotency_key": "idem_DSP-DUP-1",
                "order_id": "ORD-90412",
                "gateway_name": "mock",
                "reason_code": "10.4_UNAUTHORIZED",
                "claimed_amount": 489.0,
                "currency": "USD",
                "buyer_claim_notes": "Duplicate delivery test",
            },
        )
        result = await consumer.process_message(event.model_dump_json())
        assert result["status"] == "skipped_duplicate"
        assert calls == 0
        assert len(fake_client.sent) == 0

    asyncio.run(_run())


def test_consumer_routes_malformed_payload_to_dlq():
    async def _run():
        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        consumer = KafkaDisputeConsumer(producer=producer)

        result = await consumer.process_message("{not-valid-json", source_topic="disputes.opened")
        assert result["status"] == "dlq"
        assert len(fake_client.sent) == 1
        assert fake_client.sent[0]["topic"] == "disputes.dlq"
        dlq_payload = DeadLetterEvent.model_validate_json(fake_client.sent[0]["value"])
        assert dlq_payload.source_topic == "disputes.opened"
        assert dlq_payload.raw_value == "{not-valid-json"

    asyncio.run(_run())


def test_consumer_skips_duplicate_idempotency_key():
    async def _run():
        from app.db.models import DisputeCase

        db = SessionLocal()
        try:
            db.add(
                DisputeCase(
                    dispute_id="DSP-DUP-1",
                    idempotency_key="idem_DSP-DUP-1",
                    order_id="ORD-90412",
                    gateway_provider="mock",
                    reason_code="10.4_UNAUTHORIZED",
                    reason_category="unauthorized",
                    buyer_claim="Duplicate delivery test",
                    claimed_amount=489.0,
                    currency="USD",
                    status="packet_ready",
                )
            )
            db.commit()
        finally:
            db.close()

        calls = 0

        def should_not_run(_: DisputeInput):
            nonlocal calls
            calls += 1
            return {}

        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        consumer = KafkaDisputeConsumer(producer=producer, agent_runner=should_not_run)

        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-DUP-1",
            payload={
                "dispute_id": "DSP-DUP-1",
                "idempotency_key": "idem_DSP-DUP-1",
                "order_id": "ORD-90412",
                "gateway_name": "mock",
                "reason_code": "10.4_UNAUTHORIZED",
                "claimed_amount": 489.0,
                "currency": "USD",
                "buyer_claim_notes": "Duplicate delivery test",
            },
        )
        result = await consumer.process_message(event.model_dump_json())
        assert result["status"] == "skipped_duplicate"
        assert calls == 0
        assert len(fake_client.sent) == 0

    asyncio.run(_run())


def test_simulator_returns_event_tracking_with_kafka_disabled():
    async def _run():
        settings = get_settings()
        assert settings.KAFKA_ENABLED is False
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            res = await client.post(
                "/api/v1/simulator/dispute",
                json={
                    "order_id": "ORD-90412",
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Cardholder disputes purchase.",
                    "claimed_amount": 489.0,
                    "currency": "USD",
                },
            )
            assert res.status_code == 201
            body = res.json()
            assert body["event_id"].startswith("evt_")
            assert body["event_status"] == "direct_execution"
            assert body["status"] == "packet_ready"

    asyncio.run(_run())


def test_consumer_skips_duplicate_idempotency_key():
    async def _run():
        from app.db.models import DisputeCase

        db = SessionLocal()
        try:
            db.add(
                DisputeCase(
                    dispute_id="DSP-DUP-1",
                    idempotency_key="idem_DSP-DUP-1",
                    order_id="ORD-90412",
                    gateway_provider="mock",
                    reason_code="10.4_UNAUTHORIZED",
                    reason_category="unauthorized",
                    buyer_claim="Duplicate delivery test",
                    claimed_amount=489.0,
                    currency="USD",
                    status="packet_ready",
                )
            )
            db.commit()
        finally:
            db.close()

        calls = 0

        def should_not_run(_: DisputeInput):
            nonlocal calls
            calls += 1
            return {}

        fake_client = FakeAIOKafkaProducer()
        producer = KafkaEventProducer(producer_client=fake_client)
        consumer = KafkaDisputeConsumer(producer=producer, agent_runner=should_not_run)

        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id="ORD-90412",
            dispute_id="DSP-DUP-1",
            payload={
                "dispute_id": "DSP-DUP-1",
                "idempotency_key": "idem_DSP-DUP-1",
                "order_id": "ORD-90412",
                "gateway_name": "mock",
                "reason_code": "10.4_UNAUTHORIZED",
                "claimed_amount": 489.0,
                "currency": "USD",
                "buyer_claim_notes": "Duplicate delivery test",
            },
        )
        result = await consumer.process_message(event.model_dump_json())
        assert result["status"] == "skipped_duplicate"
        assert calls == 0
        assert len(fake_client.sent) == 0

    asyncio.run(_run())
