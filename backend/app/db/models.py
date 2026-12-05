"""SQLAlchemy ORM models for gateways, orders, disputes, and evidence packets."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GatewayConnector(Base):
    """Connected merchant payment gateway with AES-256-GCM encrypted credentials."""

    __tablename__ = "gateway_connectors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)  # stripe, adyen, razorpay, mock
    environment: Mapped[str] = mapped_column(String(32), default="sandbox")
    status: Mapped[str] = mapped_column(String(32), default="connected")
    encrypted_credentials: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    masked_preview: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    webhook_endpoint: Mapped[str] = mapped_column(String(255), default="/api/v1/disputes/webhook")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    orders: Mapped[List["OrderRecord"]] = relationship(back_populates="gateway")


class OrderRecord(Base):
    """Monitored order with checkout telemetry, 3DS/OTP status, delivery proof, and usage logs."""

    __tablename__ = "order_records"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    gateway_id: Mapped[str] = mapped_column(ForeignKey("gateway_connectors.id"), nullable=False)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(180), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_type: Mapped[str] = mapped_column(String(32), default="physical_and_digital")

    # Checkout & Auth Telemetry
    checkout_ip: Mapped[str] = mapped_column(String(64), nullable=False)
    checkout_location: Mapped[str] = mapped_column(String(160), nullable=False)
    device_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    historical_ips: Mapped[List[str]] = mapped_column(JSON, default=list)
    historical_devices: Mapped[List[str]] = mapped_column(JSON, default=list)
    otp_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    three_ds_status: Mapped[str] = mapped_column(String(64), default="not_enrolled")
    avs_result: Mapped[str] = mapped_column(String(32), default="unavailable")
    cvv_match: Mapped[bool] = mapped_column(Boolean, default=False)

    # Delivery & Post-Purchase Usage Logs
    shipping_address: Mapped[str] = mapped_column(String(255), default="")
    courier_name: Mapped[str] = mapped_column(String(80), default="")
    tracking_number: Mapped[str] = mapped_column(String(80), default="")
    delivery_status: Mapped[str] = mapped_column(String(48), default="pending")
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_proof: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    post_purchase_logs: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)

    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    gateway: Mapped["GatewayConnector"] = relationship(back_populates="orders")
    disputes: Mapped[List["DisputeCase"]] = relationship(back_populates="order")


class DisputeCase(Base):
    """Ingested chargeback dispute with contradiction analysis and representment packet."""

    __tablename__ = "dispute_cases"

    dispute_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("order_records.order_id"), nullable=False)
    gateway_provider: Mapped[str] = mapped_column(String(64), default="mock")
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_category: Mapped[str] = mapped_column(String(64), nullable=False)  # unauthorized, item_not_received, etc.
    buyer_claim: Mapped[str] = mapped_column(Text, nullable=False)
    claimed_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD")

    status: Mapped[str] = mapped_column(String(32), default="ingested")
    contradiction_score: Mapped[int] = mapped_column(Integer, default=0)
    risk_level: Mapped[str] = mapped_column(String(32), default="PENDING")
    recommended_action: Mapped[str] = mapped_column(String(64), default="PENDING_REVIEW")

    proof_flags: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    collected_evidence: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    rebuttal_narrative: Mapped[str] = mapped_column(Text, default="")
    rebuttal_source: Mapped[str] = mapped_column(String(64), default="pending")
    agent_trace: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    packet_manifest: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)

    disputed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    order: Mapped["OrderRecord"] = relationship(back_populates="disputes")
