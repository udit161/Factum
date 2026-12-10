"""Orchestration service connecting LangGraph arbitration to DB persistence and packet generation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_agent
from app.db.models import DisputeCase, MonitoredOrder
from app.schemas.dispute import ContradictionReport, DisputeInput
from app.schemas.packet import RebuttalDraft
from app.services.packet_generator import save_representment_packet


def execute_dispute_arbitration(dispute_id: str, db: Session) -> DisputeCase:
    """Load DisputeCase + MonitoredOrder, run LangGraph workflow, persist results, and build PDF/JSON packet."""
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise ValueError(f"Dispute '{dispute_id}' not found")

    order = db.query(MonitoredOrder).filter(MonitoredOrder.order_id == dispute.order_id).first()
    if order is None:
        raise ValueError(f"MonitoredOrder '{dispute.order_id}' not found for dispute '{dispute_id}'")

    dispute_input = DisputeInput(
        dispute_id=dispute.dispute_id,
        order_id=order.order_id,
        gateway_name=dispute.gateway_provider,
        reason_code=dispute.reason_code,
        claimed_amount=dispute.claimed_amount,
        currency=dispute.currency,
        buyer_claim_notes=dispute.buyer_claim,
    )

    state = run_arbitration_agent(dispute_input, db=db)

    report: ContradictionReport | None = state.get("contradiction_report")
    draft: RebuttalDraft | None = state.get("rebuttal_draft")

    db.refresh(dispute)
    if report is not None:
        dispute.verdict_leaning = report.verdict_leaning
    dispute.agent_trace_json = list(state.get("agent_trace") or dispute.agent_trace or [])
    if draft is not None:
        dispute.rebuttal_json = draft.model_dump()
    if not dispute.idempotency_key:
        dispute.idempotency_key = f"idem_{dispute.dispute_id}"

    db.commit()
    save_representment_packet(dispute, db=db, report=report, draft=draft)
    db.refresh(dispute)
    return dispute
