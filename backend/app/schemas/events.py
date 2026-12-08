"""Typed Kafka event envelope schemas for Arbitrate AI."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from pydantic import BaseModel, Field


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class DisputeEventEnvelope(BaseModel):
    """Canonical Kafka event envelope partitioned by `order_id`."""

    event_id: str = Field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:12]}")
    event_type: str
    occurred_at: str = Field(default_factory=_utc_now_iso)
    order_id: str
    dispute_id: str
    partition_key: str = ""
    payload: Dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context: Any) -> None:
        if not self.partition_key:
            self.partition_key = self.order_id


class DeadLetterEvent(BaseModel):
    """Dead-letter envelope routed to `disputes.dlq` on unrecoverable errors."""

    event_id: str = Field(default_factory=lambda: f"dlq_{uuid.uuid4().hex[:12]}")
    failed_at: str = Field(default_factory=_utc_now_iso)
    source_topic: str
    error: str
    raw_value: str
