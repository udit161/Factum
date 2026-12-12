from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DisputeInput(BaseModel):
    """Typed input contract for a chargeback dispute entering the arbitration pipeline."""

    dispute_id: str
    order_id: str
    gateway_name: str = "mock"
    reason_code: str = Field(..., description="e.g., 10.4_UNAUTHORIZED, 13.1_ITEM_NOT_RECEIVED")
    claimed_amount: float = Field(..., gt=0)
    currency: str = "USD"
    buyer_claim_notes: str = ""


class EvidenceBundle(BaseModel):
    """Aggregated order, telemetry, authentication, fulfillment, and usage evidence."""

    order_id: str
    order_details: Dict[str, Any] = Field(default_factory=dict)
    checkout_ip: str = ""
    checkout_geo: str = ""
    device_fingerprint: str = ""
    otp_verified: bool = False
    three_ds_status: str = "not_enrolled"
    avs_result: str = "unavailable"
    cvv_match: bool = False
    shipping_status: str = "pending"
    delivery_status: str = "pending"
    purchased_at: Optional[str] = None
    delivered_at: Optional[str] = None
    delivery_proof: Dict[str, Any] = Field(default_factory=dict)
    post_purchase_usage_logs: List[Dict[str, Any]] = Field(default_factory=list)
    historical_ips: List[str] = Field(default_factory=list)
    historical_devices: List[str] = Field(default_factory=list)
    historical_session_baselines: Dict[str, Any] = Field(default_factory=dict)


class FactCheckItem(BaseModel):
    """Single deterministic rule check comparing buyer claim against hard evidence."""

    rule_id: str
    label: str
    passed: bool
    evidence_summary: str
    contradicts_claim: bool
    weight: float = Field(..., ge=0.0, le=1.0)


class ContradictionReport(BaseModel):
    """Structured contradiction scoring output (0.0 - 1.0) from deterministic rules."""

    contradiction_score: float = Field(..., ge=0.0, le=1.0)
    verdict_leaning: str
    fact_checks: List[FactCheckItem] = Field(default_factory=list)
    contradiction_highlights: List[str] = Field(default_factory=list)
    missing_signals: List[str] = Field(default_factory=list)


class WebhookDisputePayload(BaseModel):
    dispute_id: str
    order_id: str
    gateway_provider: str = "mock"
    reason_code: str = Field(..., description="e.g., 10.4_UNAUTHORIZED, 13.1_ITEM_NOT_RECEIVED")
    buyer_claim: str = Field(..., min_length=5)
    claimed_amount: float = Field(..., gt=0)
    currency: str = "USD"
    run_async: bool = False


class ProofFlag(BaseModel):
    rule_id: str
    category: str
    severity: str
    contradicts_claim: bool
    weight: int
    summary: str
    evidence_refs: List[str] = Field(default_factory=list)


class AgentTraceStep(BaseModel):
    node: str
    status: str
    started_at: str
    completed_at: str
    summary: str
    details: Dict[str, Any] = Field(default_factory=dict)


class DisputeRead(BaseModel):
    dispute_id: str
    order_id: str
    gateway_provider: str
    reason_code: str
    reason_category: str
    buyer_claim: str
    claimed_amount: float
    currency: str
    status: str
    contradiction_score: int
    risk_level: str
    recommended_action: str
    proof_flags: List[Dict[str, Any]]
    collected_evidence: Dict[str, Any]
    rebuttal_narrative: str
    rebuttal_source: str
    agent_trace: List[Dict[str, Any]]
    packet_manifest: Dict[str, Any]
    uploaded_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    submitted_at: Optional[datetime] = None
    outcome_status: Optional[str] = None
    outcome_notes: str = ""
    outcome_recorded_at: Optional[datetime] = None
    disputed_at: datetime
    updated_at: datetime
    customer_name: Optional[str] = None
    product_name: Optional[str] = None
    event_id: Optional[str] = None
    event_status: Optional[str] = None

    model_config = {"from_attributes": True}


class OutcomeUpdateRequest(BaseModel):
    outcome: str = Field(..., pattern="^(WON|LOST|EXPIRED)$")
    notes: str = ""


class SubmitRepresentmentRequest(BaseModel):
    gateway_id: Optional[str] = None
    notes: str = ""
