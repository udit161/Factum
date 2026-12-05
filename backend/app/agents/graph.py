"""LangGraph StateGraph compilation and runner for dispute arbitration."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.nodes import ArbitrationState, make_nodes


def build_arbitration_graph(db: Session):
    """Build and compile the 5-stage LangGraph arbitration pipeline."""
    nodes = make_nodes(db)
    graph = StateGraph(ArbitrationState)

    graph.add_node("ingest_dispute", nodes["ingest_dispute"])
    graph.add_node("collect_evidence", nodes["collect_evidence"])
    graph.add_node("evaluate_contradictions", nodes["evaluate_contradictions"])
    graph.add_node("generate_rebuttal", nodes["generate_rebuttal"])
    graph.add_node("compile_packet", nodes["compile_packet"])

    graph.add_edge(START, "ingest_dispute")
    graph.add_edge("ingest_dispute", "collect_evidence")
    graph.add_edge("collect_evidence", "evaluate_contradictions")
    graph.add_edge("evaluate_contradictions", "generate_rebuttal")
    graph.add_edge("generate_rebuttal", "compile_packet")
    graph.add_edge("compile_packet", END)

    return graph.compile()


def run_arbitration_pipeline(db: Session, dispute_id: str) -> ArbitrationState:
    """Execute the full LangGraph arbitration workflow for a dispute."""
    compiled = build_arbitration_graph(db)
    return compiled.invoke({"dispute_id": dispute_id, "agent_trace": []})
