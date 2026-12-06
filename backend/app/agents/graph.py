"""LangGraph StateGraph compilation and runner for dispute arbitration."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.nodes import make_nodes
from app.agents.state import ArbitrationState
from app.db.models import DisputeCase
from app.db.session import SessionLocal
from app.schemas.dispute import DisputeInput
from app.services.evidence_collector import classify_reason_category


def route_after_sufficiency(state: ArbitrationState) -> str:
    """Conditional router based on `assess_evidence_sufficiency_node` output."""
    if state.get("evidence_sufficiency") == "low_confidence":
        return "caveat_rebuttal"
    return "full_rebuttal"


def build_arbitration_graph(db: Session):
    """Build and compile the 6-stage LangGraph arbitration pipeline with conditional routing."""
    nodes = make_nodes(db)
    graph = StateGraph(ArbitrationState)

    graph.add_node("ingest_dispute_node", nodes["ingest_dispute_node"])
    graph.add_node("collect_evidence_node", nodes["collect_evidence_node"])
    graph.add_node("evaluate_contradictions_node", nodes["evaluate_contradictions_node"])
    graph.add_node("assess_evidence_sufficiency_node", nodes["assess_evidence_sufficiency_node"])
    graph.add_node("draft_rebuttal_node", nodes["draft_rebuttal_node"])
    graph.add_node("verify_grounding_node", nodes["verify_grounding_node"])
    graph.add_node("compile_packet_node", nodes["compile_packet_node"])

    graph.add_edge(START, "ingest_dispute_node")
    graph.add_edge("ingest_dispute_node", "collect_evidence_node")
    graph.add_edge("collect_evidence_node", "evaluate_contradictions_node")
    graph.add_edge("evaluate_contradictions_node", "assess_evidence_sufficiency_node")
    graph.add_conditional_edges(
        "assess_evidence_sufficiency_node",
        route_after_sufficiency,
        {
            "full_rebuttal": "draft_rebuttal_node",
            "caveat_rebuttal": "draft_rebuttal_node",
        },
    )
    graph.add_edge("draft_rebuttal_node", "verify_grounding_node")
    graph.add_edge("verify_grounding_node", "compile_packet_node")
    graph.add_edge("compile_packet_node", END)

    return graph.compile()


def run_arbitration_pipeline(db: Session, dispute_id: str) -> ArbitrationState:
    """Execute the full LangGraph arbitration workflow for an existing DB dispute."""
    compiled = build_arbitration_graph(db)
    return compiled.invoke(
        {
            "dispute_id": dispute_id,
            "step_traces": [],
            "agent_trace": [],
            "errors": [],
        }
    )


def run_arbitration_agent(dispute_input: DisputeInput, db: Session | None = None) -> ArbitrationState:
    """Clean entry function accepting a typed `DisputeInput` and returning final `ArbitrationState`."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        existing = (
            session.query(DisputeCase)
            .filter(DisputeCase.dispute_id == dispute_input.dispute_id)
            .first()
        )
        if existing is None:
            dispute = DisputeCase(
                dispute_id=dispute_input.dispute_id,
                order_id=dispute_input.order_id,
                gateway_provider=dispute_input.gateway_name,
                reason_code=dispute_input.reason_code,
                reason_category=classify_reason_category(
                    dispute_input.reason_code, dispute_input.buyer_claim_notes
                ),
                buyer_claim=dispute_input.buyer_claim_notes or "Dispute submitted via arbitration agent.",
                claimed_amount=dispute_input.claimed_amount,
                currency=dispute_input.currency,
                status="ingested",
            )
            session.add(dispute)
            session.commit()

        compiled = build_arbitration_graph(session)
        return compiled.invoke(
            {
                "dispute_input": dispute_input,
                "dispute_id": dispute_input.dispute_id,
                "step_traces": [],
                "agent_trace": [],
                "errors": [],
            }
        )
    finally:
        if owns_session:
            session.close()
