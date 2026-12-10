"""Async Kafka consumer worker that triggers LangGraph arbitration on `disputes.opened`."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Dict, Optional

from app.agents.graph import run_arbitration_agent
from app.config import get_settings
from app.db.models import DisputeCase
from app.db.session import SessionLocal
from app.messaging.producer import KafkaEventProducer, get_kafka_producer
from app.schemas.dispute import DisputeInput
from app.schemas.events import DeadLetterEvent, DisputeEventEnvelope

logger = logging.getLogger(__name__)

try:
    from aiokafka import AIOKafkaConsumer  # type: ignore

    AIOKAFKA_AVAILABLE = True
except ImportError:  # pragma: no cover
    AIOKafkaConsumer = None  # type: ignore
    AIOKAFKA_AVAILABLE = False


class KafkaDisputeConsumer:
    """Consumes `disputes.opened`, runs LangGraph arbitration, emits downstream events, and routes failures to DLQ."""

    def __init__(
        self,
        producer: Optional[KafkaEventProducer] = None,
        agent_runner: Optional[Callable[[DisputeInput], Dict[str, Any]]] = None,
        consumer_client: Optional[Any] = None,
    ) -> None:
        self._settings = get_settings()
        self._producer = producer or get_kafka_producer()
        self._agent_runner = agent_runner or run_arbitration_agent
        self._consumer = consumer_client
        self._task: Optional[asyncio.Task] = None
        self._running = False

    async def process_message(self, raw_value: bytes | str, source_topic: Optional[str] = None) -> Dict[str, Any]:
        """Deserialize a `disputes.opened` message, run LangGraph, emit downstream events, or route to DLQ."""
        topic = source_topic or self._settings.KAFKA_TOPIC_DISPUTES_OPENED
        raw_str = raw_value.decode("utf-8", errors="replace") if isinstance(raw_value, (bytes, bytearray)) else str(raw_value)

        try:
            envelope = DisputeEventEnvelope.model_validate_json(raw_str)
            dispute_input = DisputeInput.model_validate(envelope.payload)
            idempotency_key = str(envelope.payload.get("idempotency_key") or f"idem_{dispute_input.dispute_id}")

            # Deduplicate retried Kafka deliveries before running the LangGraph pipeline
            db = SessionLocal()
            try:
                existing = (
                    db.query(DisputeCase)
                    .filter(
                        (DisputeCase.idempotency_key == idempotency_key)
                        | (DisputeCase.dispute_id == dispute_input.dispute_id)
                    )
                    .first()
                )
                if existing is not None and existing.status == "packet_ready":
                    logger.info(
                        "Skipping duplicate Kafka delivery for dispute_id=%s (idempotency_key=%s)",
                        dispute_input.dispute_id,
                        idempotency_key,
                    )
                    return {
                        "status": "skipped_duplicate",
                        "dispute_id": dispute_input.dispute_id,
                        "idempotency_key": idempotency_key,
                    }
            finally:
                db.close()

            state = self._agent_runner(dispute_input)

            report = state.get("contradiction_report")
            draft = state.get("rebuttal_draft")
            packet = state.get("representment_packet")
            evidence = state.get("evidence") or {}

            evidence_event = DisputeEventEnvelope(
                event_type="evidence.collected",
                order_id=dispute_input.order_id,
                dispute_id=dispute_input.dispute_id,
                partition_key=dispute_input.order_id,
                payload={
                    "evidence_sources": evidence.get("evidence_sources", {}),
                    "contradiction_score": report.contradiction_score if report else 0.0,
                    "verdict_leaning": report.verdict_leaning if report else "unknown",
                },
            )
            await self._producer.publish_event(self._settings.KAFKA_TOPIC_EVIDENCE_COLLECTED, evidence_event)

            rebuttal_event = DisputeEventEnvelope(
                event_type="rebuttals.drafted",
                order_id=dispute_input.order_id,
                dispute_id=dispute_input.dispute_id,
                partition_key=dispute_input.order_id,
                payload={
                    "grounding_score": draft.grounding_score if draft else 1.0,
                    "grounding_verified": draft.grounding_verified if draft else True,
                    "packet_id": packet.packet_id if packet else f"PKT-{dispute_input.dispute_id}",
                    "pdf_path_or_url": packet.pdf_path_or_url if packet else f"/api/v1/disputes/{dispute_input.dispute_id}/packet/pdf",
                },
            )
            await self._producer.publish_event(self._settings.KAFKA_TOPIC_REBUTTALS_DRAFTED, rebuttal_event)

            return {
                "status": "processed",
                "dispute_id": dispute_input.dispute_id,
                "order_id": dispute_input.order_id,
                "emitted_events": [evidence_event.event_id, rebuttal_event.event_id],
            }
        except Exception as exc:
            logger.error("Failed to process Kafka message from '%s', routing to DLQ: %s", topic, exc)
            dlq = DeadLetterEvent(
                source_topic=topic,
                error=f"{type(exc).__name__}: {exc}",
                raw_value=raw_str,
            )
            await self._producer.publish_raw(
                topic=self._settings.KAFKA_TOPIC_DISPUTES_DLQ,
                key="dlq",
                raw_json=dlq.model_dump_json(),
            )
            return {
                "status": "dlq",
                "dlq_event_id": dlq.event_id,
                "error": dlq.error,
            }

    async def start(self) -> None:
        if not self._settings.KAFKA_ENABLED:
            logger.info("Kafka disabled (KAFKA_ENABLED=false); consumer not started.")
            return
        if not AIOKAFKA_AVAILABLE:
            logger.warning("aiokafka not installed; consumer cannot start.")
            return

        try:
            self._consumer = AIOKafkaConsumer(
                self._settings.KAFKA_TOPIC_DISPUTES_OPENED,
                bootstrap_servers=self._settings.KAFKA_BOOTSTRAP_SERVERS,
                group_id=self._settings.KAFKA_CONSUMER_GROUP,
                enable_auto_commit=False,
                auto_offset_reset="earliest",
            )
            await self._consumer.start()
            self._running = True
            self._task = asyncio.create_task(self._consume_loop())
            logger.info("Kafka consumer subscribed to '%s'", self._settings.KAFKA_TOPIC_DISPUTES_OPENED)
        except Exception as exc:
            logger.warning("Kafka consumer failed to start (%s); continuing without background consumer.", exc)
            self._consumer = None
            self._running = False

    async def _consume_loop(self) -> None:
        if self._consumer is None:
            return
        try:
            async for msg in self._consumer:
                if not self._running:
                    break
                await self.process_message(msg.value, source_topic=msg.topic)
                await self._consumer.commit()
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Kafka consume loop terminated with error: %s", exc)

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._consumer is not None:
            try:
                await self._consumer.stop()
            except Exception as exc:
                logger.warning("Error stopping Kafka consumer: %s", exc)


async def run_worker_forever() -> None:
    """Standalone worker entrypoint (`python -m app.messaging.consumer`)."""
    producer = get_kafka_producer()
    await producer.start()
    consumer = KafkaDisputeConsumer(producer=producer)
    await consumer.start()
    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        await consumer.stop()
        await producer.stop()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(run_worker_forever())
