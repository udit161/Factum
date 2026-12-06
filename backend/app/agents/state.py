"""Typed LangGraph state definition for the Arbitrate AI workflow."""

from __future__ import annotations

from typing import Any, Dict, List, TypedDict

from app.schemas.dispute import ContradictionReport, DisputeInput, EvidenceBundle
from app.schemas.packet import AgentStepTrace, RebuttalDraft, RepresentmentPacket


class ArbitrationState(TypedDict, total=False):
    """Shared state passed across LangGraph arbitration nodes."""

    # Typed Step-1 contracts
    dispute_input: DisputeInput
    evidence_bundle: EvidenceBundle
    contradiction_report: ContradictionReport
    rebuttal_draft: RebuttalDraft
    representment_packet: RepresentmentPacket
    step_traces: List[AgentStepTrace]
    errors: List[str]
    evidence_sufficiency: str

    # Pipeline persistence / compatibility fields
    dispute_id: str
    order_id: str
    reason_code: str
    reason_category: str
    buyer_claim: str
    claimed_amount: float
    currency: str
    evidence: Dict[str, Any]
    contradiction_score: int
    risk_level: str
    recommended_action: str
    proof_flags: List[Dict[str, Any]]
    rebuttal_narrative: str
    rebuttal_source: str
    packet_manifest: Dict[str, Any]
    agent_trace: List[Dict[str, Any]]
    status: str
