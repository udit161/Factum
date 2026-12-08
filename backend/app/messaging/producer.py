"""Async Kafka producer wrapper with `order_id` partitioning and graceful fallback."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.config import get_settings
from app.schemas.events import DisputeEventEnvelope

logger = logging.getLogger(__name__)

try:
    from aiokafka import AIOKafkaProducer  # type: ignore

    AIOKAFKA_AVAILABLE = True
except ImportError:  # pragma: no cover
    AIOKafkaProducer = None  # type: ignore
    AIOKAFKA_AVAILABLE = False


class KafkaEventProducer:
    """Non-blocking async Kafka producer that partitions by `order_id`."""

    def __init__(self, producer_client: Optional[Any] = None) -> None:
        self._settings = get_settings()
        self._producer = producer_client
        self._started = producer_client is not None

    async def start(self) -> None:
        if not self._settings.KAFKA_ENABLED:
            logger.info("Kafka disabled (KAFKA_ENABLED=false); producer running in no-op mode.")
            return
        if self._started:
            return
        if not AIOKAFKA_AVAILABLE:
            logger.warning("aiokafka not installed; producer falling back to no-op mode.")
            return

        try:
            self._producer = AIOKafkaProducer(
                bootstrap_servers=self._settings.KAFKA_BOOTSTRAP_SERVERS,
                key_serializer=lambda k: k.encode("utf-8") if isinstance(k, str) else k,
                value_serializer=lambda v: v.encode("utf-8") if isinstance(v, str) else v,
            )
            await self._producer.start()
            self._started = True
            logger.info("Kafka producer connected to %s", self._settings.KAFKA_BOOTSTRAP_SERVERS)
        except Exception as exc:
            logger.warning("Kafka broker unreachable (%s); producer falling back to no-op mode.", exc)
            self._producer = None
            self._started = False

    async def stop(self) -> None:
        if self._producer is not None and self._started:
            try:
                await self._producer.stop()
            except Exception as exc:
                logger.warning("Error stopping Kafka producer: %s", exc)
            finally:
                self._started = False

    async def publish_event(self, topic: str, event: DisputeEventEnvelope) -> Dict[str, Any]:
        """Publish an event envelope partitioned by `order_id` (UTF-8 encoded key)."""
        partition_key = event.partition_key or event.order_id
        if not self._settings.KAFKA_ENABLED and self._producer is None:
            return {
                "published": False,
                "status": "skipped_disabled",
                "topic": topic,
                "event_id": event.event_id,
                "partition_key": partition_key,
            }

        if self._producer is None:
            await self.start()

        if self._producer is None:
            return {
                "published": False,
                "status": "fallback_unreachable",
                "topic": topic,
                "event_id": event.event_id,
                "partition_key": partition_key,
            }

        try:
            await self._producer.send_and_wait(
                topic=topic,
                key=partition_key,
                value=event.model_dump_json(),
            )
            return {
                "published": True,
                "status": "published",
                "topic": topic,
                "event_id": event.event_id,
                "partition_key": partition_key,
            }
        except Exception as exc:
            logger.warning("Kafka publish failed for topic '%s': %s", topic, exc)
            return {
                "published": False,
                "status": f"fallback_error:{type(exc).__name__}",
                "topic": topic,
                "event_id": event.event_id,
                "partition_key": partition_key,
            }

    async def publish_raw(self, topic: str, key: str, raw_json: str) -> bool:
        """Publish raw JSON payload (used for dead-letter routing)."""
        if self._producer is None:
            return False
        try:
            await self._producer.send_and_wait(topic=topic, key=key, value=raw_json)
            return True
        except Exception as exc:
            logger.warning("Failed to publish raw message to '%s': %s", topic, exc)
            return False


_global_producer: Optional[KafkaEventProducer] = None


def get_kafka_producer() -> KafkaEventProducer:
    """Return singleton KafkaEventProducer instance."""
    global _global_producer
    if _global_producer is None:
        _global_producer = KafkaEventProducer()
    return _global_producer
