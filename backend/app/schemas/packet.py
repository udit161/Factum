from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from app.schemas.dispute import ContradictionReport


class GroundedClaim(BaseModel):
    """A single factual claim linked to exact supporting evidence keys."""

    claim_text: str
    supporting_evidence_keys: List[str] = Field(default_factory=list)
    is_verified_fact: bool = False


class RebuttalDraft(BaseModel):
    """Structured merchant rebuttal narrative grounded in retrieved evidence."""

    executive_summary: str
    grounded_claims: List[GroundedClaim] = Field(default_factory=list)
    key_contradictions: List[str] = Field(default_factory=list)
    rebuttal_narrative: str
    missing_evidence: List[str] = Field(default_factory=list)
    unverified_gaps: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    grounding_score: float = Field(default=1.0, ge=0.0, le=1.0)
    grounding_verified: bool = True


class AgentStepTrace(BaseModel):
    """Execution trace entry for a single LangGraph workflow step."""

    step_name: str
    status: str
    started_at: str
    completed_at: str
    summary: str


class RepresentmentPacket(BaseModel):
    """Complete bank-ready representment packet contract."""

    packet_id: str
    dispute_id: str
    order_id: str
    generated_at: str
    contradiction_report: ContradictionReport
    rebuttal_draft: RebuttalDraft
    evidence_timeline: List[Dict[str, Any]] = Field(default_factory=list)
    json_manifest: Dict[str, Any] = Field(default_factory=dict)
    pdf_path_or_url: str


class RepresentmentPacketManifest(BaseModel):
    packet_id: str
    generated_at: str
    dispute_id: str
    order_id: str
    merchant_recommendation: str
    contradiction_score: int
    risk_level: str
    dispute_summary: Dict[str, Any]
    timeline: List[Dict[str, Any]]
    proof_flags: List[Dict[str, Any]]
    supporting_evidence: Dict[str, Any]
    rebuttal_narrative: str
    rebuttal_source: str
