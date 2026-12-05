from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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
    disputed_at: datetime
    updated_at: datetime
    customer_name: Optional[str] = None
    product_name: Optional[str] = None

    model_config = {"from_attributes": True}
