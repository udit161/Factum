"""LangGraph workflow nodes: ingest_dispute -> collect_evidence -> evaluate_contradictions -> generate_rebuttal -> compile_packet."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, TypedDict

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import DisputeCase
from app.services.contradiction_engine import evaluate_contradictions
from app.services.evidence_collector import classify_reason_category, collect_order_evidence
from app.services.packet_generator import build_packet_manifest

logger = logging.getLogger(__name__)


class ArbitrationState(TypedDict, total=False):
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


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append_trace(
    state: ArbitrationState,
    node: str,
    started_at: str,
    summary: str,
    details: Dict[str, Any] | None = None,
) -> List[Dict[str, Any]]:
    trace = list(state.get("agent_trace") or [])
    trace.append(
        {
            "node": node,
            "status": "completed",
            "started_at": started_at,
            "completed_at": _now_iso(),
            "summary": summary,
            "details": details or {},
        }
    )
    return trace


def _build_deterministic_rebuttal(state: ArbitrationState) -> str:
    """Grounded fallback rebuttal when GOOGLE_API_KEY is unset or Gemini call fails."""
    evidence = state.get("evidence", {})
    customer = evidence.get("customer", {})
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})
    flags = [f for f in state.get("proof_flags", []) if f.get("contradicts_claim")]

    lines = [
        f"MERCHANT REPRESENTMENT STATEMENT — DISPUTE {state.get('dispute_id')} (ORDER {state.get('order_id')})",
        "",
        f"We respectfully contest the cardholder's claim ('{state.get('buyer_claim')}') under reason code {state.get('reason_code')} "
        f"for {state.get('currency')} {state.get('claimed_amount', 0):.2f}.",
        "",
        "Key Factual Contradictions Identified:",
    ]
    for idx, flag in enumerate(flags, start=1):
        lines.append(f"{idx}. [{flag['category']}] {flag['summary']}")

    if not flags:
        lines.append(
            "1. No strong deterministic contradictions were triggered; manual merchant review is advised before representment."
        )

    lines.extend(
        [
            "",
            "Supporting Transaction & Identity Telemetry:",
            f"- Cardholder: {customer.get('name', 'N/A')} ({customer.get('email', 'N/A')})",
            f"- Checkout IP & Location: {telemetry.get('checkout_ip', 'N/A')} ({telemetry.get('checkout_location', 'N/A')}) | "
            f"Matches Historical IP: {telemetry.get('ip_matches_history')}",
            f"- Device Fingerprint: {telemetry.get('device_fingerprint', 'N/A')} | "
            f"Matches Historical Device: {telemetry.get('device_matches_history')}",
            f"- Authentication: OTP Verified={auth.get('otp_verified')}, 3DS={auth.get('three_ds_status')}, "
            f"AVS={auth.get('avs_result')}, CVV Match={auth.get('cvv_match')}",
            f"- Fulfillment: {fulfillment.get('courier_name', 'N/A')} ({fulfillment.get('tracking_number', 'N/A')}) — "
            f"Status={fulfillment.get('delivery_status', 'N/A')}, Delivered At={fulfillment.get('delivered_at', 'N/A')}",
            "",
            f"Conclusion: Based on a deterministic contradiction score of {state.get('contradiction_score', 0)}/100 "
            f"({state.get('risk_level')}), the merchant recommends {state.get('recommended_action')}.",
        ]
    )
    return "\n".join(lines)


def _generate_gemini_rebuttal(state: ArbitrationState) -> tuple[str, str]:
    """Generate a factual rebuttal grounded strictly in retrieved evidence via google-genai."""
    settings = get_settings()
    if not settings.GOOGLE_API_KEY:
        return _build_deterministic_rebuttal(state), "deterministic_template"

    try:
        from google import genai  # type: ignore

        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        prompt_payload = {
            "dispute_id": state.get("dispute_id"),
            "order_id": state.get("order_id"),
            "reason_code": state.get("reason_code"),
            "reason_category": state.get("reason_category"),
            "buyer_claim": state.get("buyer_claim"),
            "claimed_amount": state.get("claimed_amount"),
            "currency": state.get("currency"),
            "contradiction_score": state.get("contradiction_score"),
            "risk_level": state.get("risk_level"),
            "recommended_action": state.get("recommended_action"),
            "proof_flags": state.get("proof_flags"),
            "evidence": state.get("evidence"),
        }
        system_instruction = (
            "You are a senior chargeback representment analyst drafting a formal, bank-ready rebuttal letter "
            "for an acquiring bank. Use ONLY the exact facts, timestamps, IP addresses, device fingerprints, "
            "3DS/OTP flags, tracking numbers, and post-purchase logs present in the provided JSON. "
            "Never invent or extrapolate any fact. Be concise, structured, and objective."
        )
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=f"{system_instruction}\n\nEVIDENCE JSON:\n{json.dumps(prompt_payload, indent=2)}",
        )
        text = (response.text or "").strip()
        if text:
            return text, f"gemini:{settings.GEMINI_MODEL}"
    except Exception as exc:
        logger.warning("Gemini rebuttal generation failed, falling back to deterministic template: %s", exc)

    return _build_deterministic_rebuttal(state), "deterministic_fallback"


def make_nodes(db: Session):
    """Create LangGraph node callables bound to a SQLAlchemy session."""

    def ingest_dispute(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute is None:
            raise ValueError(f"Dispute '{state['dispute_id']}' not found")

        category = classify_reason_category(dispute.reason_code, dispute.buyer_claim)
        dispute.reason_category = category
        dispute.status = "analyzing"
        db.commit()

        return {
            "order_id": dispute.order_id,
            "reason_code": dispute.reason_code,
            "reason_category": category,
            "buyer_claim": dispute.buyer_claim,
            "claimed_amount": dispute.claimed_amount,
            "currency": dispute.currency,
            "status": "analyzing",
            "agent_trace": _append_trace(
                state,
                node="ingest_dispute",
                started_at=started,
                summary=f"Ingested dispute {dispute.dispute_id} classified as '{category}'.",
                details={"reason_code": dispute.reason_code, "reason_category": category},
            ),
        }

    def collect_evidence(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        evidence = collect_order_evidence(db, state["order_id"], dispute=dispute)
        if dispute:
            dispute.collected_evidence = evidence
            db.commit()

        return {
            "evidence": evidence,
            "agent_trace": _append_trace(
                state,
                node="collect_evidence",
                started_at=started,
                summary=f"Aggregated telemetry, auth, fulfillment, and {len(evidence.get('post_purchase_logs', []))} post-purchase logs.",
                details={
                    "ip_match": evidence["telemetry"]["ip_matches_history"],
                    "device_match": evidence["telemetry"]["device_matches_history"],
                    "timeline_events": len(evidence.get("timeline", [])),
                },
            ),
        }

    def evaluate_contradictions_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        result = evaluate_contradictions(
            reason_category=state["reason_category"],
            evidence=state["evidence"],
        )
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute:
            dispute.contradiction_score = result["contradiction_score"]
            dispute.risk_level = result["risk_level"]
            dispute.recommended_action = result["recommended_action"]
            dispute.proof_flags = result["proof_flags"]
            db.commit()

        triggered = sum(1 for f in result["proof_flags"] if f["contradicts_claim"])
        return {
            "contradiction_score": result["contradiction_score"],
            "risk_level": result["risk_level"],
            "recommended_action": result["recommended_action"],
            "proof_flags": result["proof_flags"],
            "agent_trace": _append_trace(
                state,
                node="evaluate_contradictions",
                started_at=started,
                summary=f"Computed contradiction score {result['contradiction_score']}/100 ({triggered} rule contradictions).",
                details={
                    "contradiction_score": result["contradiction_score"],
                    "risk_level": result["risk_level"],
                    "recommended_action": result["recommended_action"],
                },
            ),
        }

    def generate_rebuttal(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        narrative, source = _generate_gemini_rebuttal(state)
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute:
            dispute.rebuttal_narrative = narrative
            dispute.rebuttal_source = source
            db.commit()

        return {
            "rebuttal_narrative": narrative,
            "rebuttal_source": source,
            "agent_trace": _append_trace(
                state,
                node="generate_rebuttal",
                started_at=started,
                summary=f"Drafted grounded merchant rebuttal via '{source}'.",
                details={"rebuttal_source": source, "char_count": len(narrative)},
            ),
        }

    def compile_packet(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute is None:
            raise ValueError(f"Dispute '{state['dispute_id']}' not found")

        trace = _append_trace(
            state,
            node="compile_packet",
            started_at=started,
            summary="Compiled bank-ready JSON manifest and PDF representment packet.",
            details={"packet_id": f"PKT-{dispute.dispute_id}"},
        )
        dispute.agent_trace = trace
        dispute.status = "packet_ready"
        manifest = build_packet_manifest(dispute)
        dispute.packet_manifest = manifest
        db.commit()
        db.refresh(dispute)

        return {
            "packet_manifest": manifest,
            "agent_trace": trace,
            "status": "packet_ready",
        }

    return {
        "ingest_dispute": ingest_dispute,
        "collect_evidence": collect_evidence,
        "evaluate_contradictions": evaluate_contradictions_node,
        "generate_rebuttal": generate_rebuttal,
        "compile_packet": compile_packet,
    }
