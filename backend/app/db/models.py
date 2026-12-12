"""SQLAlchemy ORM models for gateways, monitored orders, disputes, and representment packets."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MerchantUser(Base):
    """Authenticated merchant account for JWT auth and multi-tenant scoping."""

    __tablename__ = "merchant_users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    merchant_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    merchant_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(64), default="Merchant Arbitrator")
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GatewayConnector(Base):
    """Connected merchant payment gateway with AES-256-GCM encrypted credentials."""

    __tablename__ = "gateway_connectors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String(64), default="merch_default", index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)  # stripe, adyen, razorpay, mock
    provider_name: Mapped[str] = mapped_column(String(64), default="mock")
    environment: Mapped[str] = mapped_column(String(32), default="sandbox")
    status: Mapped[str] = mapped_column(String(32), default="connected")
    encrypted_credentials: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    key_iv: Mapped[str] = mapped_column(String(128), default="")
    masked_preview: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    webhook_endpoint: Mapped[str] = mapped_column(String(255), default="/api/v1/disputes/webhook")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    orders: Mapped[List["OrderRecord"]] = relationship(back_populates="gateway")


class OrderRecord(Base):
    """Monitored order with checkout telemetry, 3DS/OTP status, delivery proof, and usage logs."""

    __tablename__ = "order_records"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True, unique=True, index=True)
    merchant_id: Mapped[str] = mapped_column(String(64), default="merch_default", index=True)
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

    # Structured JSON snapshots matching MonitoredOrder contract
    telemetry_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    auth_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    fulfillment_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    usage_logs_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)

    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    gateway: Mapped["GatewayConnector"] = relationship(back_populates="orders")
    disputes: Mapped[List["DisputeCase"]] = relationship(back_populates="order")


MonitoredOrder = OrderRecord


class DisputeCase(Base):
    """Ingested chargeback dispute with contradiction analysis and representment packet."""

    __tablename__ = "dispute_cases"

    dispute_id: Mapped[str] = mapped_column(String(64), primary_key=True, unique=True)
    merchant_id: Mapped[str] = mapped_column(String(64), default="merch_default", index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, index=True, nullable=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("order_records.order_id"), nullable=False)
    gateway_provider: Mapped[str] = mapped_column(String(64), default="mock")
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_category: Mapped[str] = mapped_column(String(64), nullable=False)
    buyer_claim: Mapped[str] = mapped_column(Text, nullable=False)
    claimed_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD")

    status: Mapped[str] = mapped_column(String(32), default="ingested")
    contradiction_score: Mapped[int] = mapped_column(Integer, default=0)
    verdict_leaning: Mapped[str] = mapped_column(String(48), default="pending")
    risk_level: Mapped[str] = mapped_column(String(32), default="PENDING")
    recommended_action: Mapped[str] = mapped_column(String(64), default="PENDING_REVIEW")

    proof_flags: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    collected_evidence: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    rebuttal_narrative: Mapped[str] = mapped_column(Text, default="")
    rebuttal_source: Mapped[str] = mapped_column(String(64), default="pending")
    rebuttal_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    agent_trace: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    agent_trace_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    packet_manifest: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    uploaded_evidence: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_status: Mapped[str | None] = mapped_column(String(32), nullable=True)  # WON, LOST, EXPIRED
    outcome_notes: Mapped[str] = mapped_column(Text, default="")
    outcome_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    disputed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    order: Mapped["OrderRecord"] = relationship(back_populates="disputes")
    packets: Mapped[List["RepresentmentPacketRecord"]] = relationship(back_populates="dispute")


class RuleCalibrationLog(Base):
    """Logs which contradiction rules fired on WON/LOST/EXPIRED disputes for weight calibration."""

    __tablename__ = "rule_calibration_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(ForeignKey("dispute_cases.dispute_id"), nullable=False, index=True)
    merchant_id: Mapped[str] = mapped_column(String(64), default="merch_default", index=True)
    rule_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    rule_weight: Mapped[int] = mapped_column(Integer, default=0)
    contradicts_claim: Mapped[bool] = mapped_column(Boolean, default=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)  # WON, LOST, EXPIRED
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RepresentmentPacketRecord(Base):
    """Persisted representment evidence packet metadata and manifest."""

    __tablename__ = "representment_packets"

    packet_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(ForeignKey("dispute_cases.dispute_id"), nullable=False, index=True)
    pdf_path: Mapped[str] = mapped_column(String(255), default="")
    manifest_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="packets")
