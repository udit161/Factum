"""LangGraph workflow nodes for Arbitrate AI.

Pipeline:
ingest_dispute_node -> collect_evidence_node -> evaluate_contradictions_node
-> assess_evidence_sufficiency_node --(conditional)--> draft_rebuttal_node -> compile_packet_node
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.state import ArbitrationState
from app.config import get_settings
from app.db.models import DisputeCase
from app.schemas.dispute import ContradictionReport, DisputeInput
from app.schemas.packet import AgentStepTrace, GroundedClaim, RebuttalDraft, RepresentmentPacket
from app.services.contradiction_engine import evaluate_contradictions
from app.services.evidence_collector import (
    classify_reason_category,
    collect_evidence_bundle,
    collect_order_evidence,
    normalize_utc_iso,
)
from app.services.packet_generator import build_packet_manifest
from app.services.rebuttal_generator import generate_rebuttal_draft

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return normalize_utc_iso(datetime.now(timezone.utc)) or datetime.now(timezone.utc).isoformat()


def _append_trace(
    state: ArbitrationState,
    step_name: str,
    started_at: str,
    summary: str,
    details: Dict[str, Any] | None = None,
    status: str = "completed",
) -> tuple[List[AgentStepTrace], List[Dict[str, Any]]]:
    completed = _now_iso()
    step_traces = list(state.get("step_traces") or [])
    step_traces.append(
        AgentStepTrace(
            step_name=step_name,
            status=status,
            started_at=started_at,
            completed_at=completed,
            summary=summary,
        )
    )

    legacy_trace = list(state.get("agent_trace") or [])
    legacy_trace.append(
        {
            "node": step_name,
            "status": status,
            "started_at": started_at,
            "completed_at": completed,
            "summary": summary,
            "details": details or {},
        }
    )
    return step_traces, legacy_trace


def _build_deterministic_rebuttal(state: ArbitrationState, low_confidence: bool = False) -> RebuttalDraft:
    """Grounded fallback RebuttalDraft when GOOGLE_API_KEY is unset or Gemini fails."""
    evidence = state.get("evidence", {})
    customer = evidence.get("customer", {})
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})
    flags = [f for f in state.get("proof_flags", []) if f.get("contradicts_claim")]
    report: ContradictionReport | None = state.get("contradiction_report")
    missing = report.missing_signals if report else []

    grounded_claims: List[GroundedClaim] = [
        GroundedClaim(
            claim_text=f"[{f['category']}] {f['summary']}",
            supporting_evidence_keys=list(f.get("evidence_refs") or []),
            is_verified_fact=True,
        )
        for f in flags
    ]
    key_contradictions = [c.claim_text for c in grounded_claims]
    if low_confidence and not key_contradictions:
        key_contradictions = [
            "Insufficient contradicting hard facts; missing signals: " + (", ".join(missing) or "none recorded")
        ]

    exec_summary = (
        f"Dispute {state.get('dispute_id')} (Order {state.get('order_id')}) under reason code "
        f"{state.get('reason_code')} for {state.get('currency')} {state.get('claimed_amount', 0):.2f} "
        f"scored {state.get('contradiction_score', 0)}/100 ({state.get('risk_level')})."
    )
    if low_confidence:
        exec_summary += " Low-confidence caveat: key corroborating telemetry or fulfillment signals are missing."

    lines = [
        f"MERCHANT REPRESENTMENT STATEMENT — DISPUTE {state.get('dispute_id')} (ORDER {state.get('order_id')})",
        "",
        f"We respectfully contest the cardholder's claim ('{state.get('buyer_claim')}') under reason code {state.get('reason_code')} "
        f"for {state.get('currency')} {state.get('claimed_amount', 0):.2f}.",
        "",
        "Key Factual Contradictions Identified:",
    ]
    for idx, item in enumerate(key_contradictions, start=1):
        lines.append(f"{idx}. {item}")

    if low_confidence and missing:
        lines.extend(
            [
                "",
                "Evidence Caveat / Missing Signals:",
                f"- The following signals were not present in merchant records: {', '.join(missing)}.",
            ]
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
            f"Conclusion: Recommended action is {state.get('recommended_action')}.",
        ]
    )

    recommended_actions = [str(state.get("recommended_action", "MANUAL_REVIEW_RECOMMENDED"))]
    if missing:
        recommended_actions.append(f"Review missing evidence signals: {', '.join(missing)}")

    return RebuttalDraft(
        executive_summary=exec_summary,
        grounded_claims=grounded_claims,
        key_contradictions=key_contradictions,
        rebuttal_narrative="\n".join(lines),
        missing_evidence=list(missing),
        unverified_gaps=list(missing),
        recommended_actions=recommended_actions,
        grounding_score=1.0,
        grounding_verified=True,
    )


def _generate_gemini_rebuttal(state: ArbitrationState, low_confidence: bool = False) -> tuple[RebuttalDraft, str, str | None]:
    """Generate a structured RebuttalDraft grounded strictly in DisputeInput, EvidenceBundle, and ContradictionReport."""
    settings = get_settings()
    fallback = _build_deterministic_rebuttal(state, low_confidence=low_confidence)
    if not settings.GOOGLE_API_KEY:
        return fallback, "deterministic_template", "GOOGLE_API_KEY unset; used deterministic template-grounded fallback."

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        dispute_input = state.get("dispute_input")
        evidence_bundle = state.get("evidence_bundle")
        contradiction_report = state.get("contradiction_report")

        context_payload = {
            "dispute_input": dispute_input.model_dump() if dispute_input else {},
            "evidence_bundle": evidence_bundle.model_dump() if evidence_bundle else {},
            "contradiction_report": contradiction_report.model_dump() if contradiction_report else {},
        }

        caveat_note = (
            "Evidence sufficiency is LOW_CONFIDENCE. Explicitly list all missing_signals in missing_evidence and "
            "recommend manual review or acceptance in recommended_actions rather than overclaiming."
            if low_confidence
            else "Draft a firm, bank-ready representment rebuttal highlighting every deterministic contradiction."
        )
        system_instruction = (
            "You are a senior chargeback representment analyst drafting a formal, bank-ready rebuttal for an acquiring bank. "
            "Rely EXCLUSIVELY on the provided DisputeInput, EvidenceBundle, and ContradictionReport JSON. "
            "Never invent or extrapolate IP addresses, device IDs, OTP statuses, tracking numbers, delivery dates, or usage durations. "
            "Explicitly list any missing evidence in missing_evidence and recommended_actions rather than filling blanks. "
            "Set grounding_verified=true only if every claim is directly supported by the provided JSON. "
            f"{caveat_note}"
        )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=settings.ARBITRATION_LLM_TEMPERATURE,
            max_output_tokens=settings.ARBITRATION_LLM_MAX_TOKENS,
            response_mime_type="application/json",
            response_schema=RebuttalDraft,
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=json.dumps(context_payload, indent=2),
            config=config,
        )
        raw_text = (response.text or "").strip()
        if raw_text:
            draft = RebuttalDraft.model_validate_json(raw_text)
            draft.grounding_verified = True
            return draft, f"gemini:{settings.GEMINI_MODEL}", None
        return fallback, "deterministic_fallback", "Gemini returned empty response; used deterministic fallback."
    except Exception as exc:
        logger.warning("Gemini rebuttal generation failed, falling back to deterministic template: %s", exc)
        return fallback, "deterministic_fallback", f"Gemini API error ({type(exc).__name__}); used deterministic fallback."


_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")

_KEY_ALIASES = {
    "auth": "authentication",
    "delivery": "fulfillment",
    "usage": "post_purchase_logs",
    "telemetry.device_match": "telemetry.device_matches_history",
    "telemetry.ip_match": "telemetry.ip_matches_history",
    "usage.active_sessions_post_order": "post_purchase_logs",
}


def _resolve_evidence_key(evidence: Dict[str, Any], key: str) -> Any:
    """Resolve a dot-path key against retrieved evidence with canonical alias support."""
    normalized = _KEY_ALIASES.get(key, key)
    prefix = normalized.split(".", 1)[0]
    if prefix in _KEY_ALIASES and "." in normalized:
        normalized = f"{_KEY_ALIASES[prefix]}.{normalized.split('.', 1)[1]}"

    current: Any = evidence
    for part in normalized.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    if current in (None, "", [], {}):
        return None
    return current


def verify_rebuttal_grounding(
    draft: RebuttalDraft,
    evidence: Dict[str, Any],
) -> tuple[RebuttalDraft, float, List[str]]:
    """Inspect every GroundedClaim against retrieved evidence; prune unverified claims."""
    evidence_blob = json.dumps(evidence, default=str)
    allowed_ips = set(_IPV4_RE.findall(evidence_blob))
    allowed_dates = set(_ISO_DATE_RE.findall(evidence_blob))

    verified_claims: List[GroundedClaim] = []
    pruned_claims: List[str] = []
    new_gaps: List[str] = list(draft.unverified_gaps or draft.missing_evidence or [])

    for claim in draft.grounded_claims:
        keys = claim.supporting_evidence_keys or []
        missing_keys = [k for k in keys if _resolve_evidence_key(evidence, k) is None]

        claim_ips = set(_IPV4_RE.findall(claim.claim_text))
        claim_dates = set(_ISO_DATE_RE.findall(claim.claim_text))
        hallucinated_ips = claim_ips - allowed_ips
        hallucinated_dates = claim_dates - allowed_dates

        if not keys or missing_keys or hallucinated_ips or hallucinated_dates:
            reason_parts = []
            if not keys:
                reason_parts.append("no supporting_evidence_keys")
            if missing_keys:
                reason_parts.append(f"missing keys: {missing_keys}")
                for mk in missing_keys:
                    if mk not in new_gaps:
                        new_gaps.append(mk)
            if hallucinated_ips:
                reason_parts.append(f"unverified IPs: {sorted(hallucinated_ips)}")
            if hallucinated_dates:
                reason_parts.append(f"unverified dates: {sorted(hallucinated_dates)}")
            pruned_claims.append(f"{claim.claim_text} ({'; '.join(reason_parts)})")
        else:
            verified_claims.append(
                GroundedClaim(
                    claim_text=claim.claim_text,
                    supporting_evidence_keys=keys,
                    is_verified_fact=True,
                )
            )

    total = len(draft.grounded_claims)
    grounding_score = round(len(verified_claims) / total, 4) if total > 0 else 1.0

    # Rebuild key_contradictions & filter pruned claim lines from narrative if any were pruned
    verified_contradictions = [c.claim_text for c in verified_claims] or draft.key_contradictions
    narrative = draft.rebuttal_narrative
    if pruned_claims:
        verified_contradictions = [c.claim_text for c in verified_claims]
        pruned_texts = [p.split(" (", 1)[0] for p in pruned_claims]
        filtered_lines = [
            line for line in narrative.splitlines() if not any(pt in line for pt in pruned_texts)
        ]
        narrative = "\n".join(filtered_lines)

    missing_combined = list(dict.fromkeys(list(draft.missing_evidence or []) + new_gaps))
    updated_draft = RebuttalDraft(
        executive_summary=draft.executive_summary,
        grounded_claims=verified_claims,
        key_contradictions=verified_contradictions,
        rebuttal_narrative=narrative,
        missing_evidence=missing_combined,
        unverified_gaps=new_gaps,
        recommended_actions=draft.recommended_actions,
        grounding_score=grounding_score,
        grounding_verified=(len(pruned_claims) == 0),
    )
    return updated_draft, grounding_score, pruned_claims


def make_nodes(db: Session):
    """Create LangGraph node callables bound to a SQLAlchemy session."""

    def ingest_dispute_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute_input = state.get("dispute_input")
        dispute_id = state.get("dispute_id") or (dispute_input.dispute_id if dispute_input else "")
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
        if dispute is None:
            raise ValueError(f"Dispute '{dispute_id}' not found")

        category = classify_reason_category(dispute.reason_code, dispute.buyer_claim)
        dispute.reason_category = category
        dispute.status = "analyzing"
        db.commit()

        typed_input = dispute_input or DisputeInput(
            dispute_id=dispute.dispute_id,
            order_id=dispute.order_id,
            gateway_name=dispute.gateway_provider,
            reason_code=dispute.reason_code,
            claimed_amount=dispute.claimed_amount,
            currency=dispute.currency,
            buyer_claim_notes=dispute.buyer_claim,
        )

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="ingest_dispute",
            started_at=started,
            summary=f"Ingested dispute {dispute.dispute_id} classified as '{category}'.",
            details={"reason_code": dispute.reason_code, "reason_category": category},
        )
        return {
            "dispute_input": typed_input,
            "dispute_id": dispute.dispute_id,
            "order_id": dispute.order_id,
            "reason_code": dispute.reason_code,
            "reason_category": category,
            "buyer_claim": dispute.buyer_claim,
            "claimed_amount": dispute.claimed_amount,
            "currency": dispute.currency,
            "status": "analyzing",
            "errors": list(state.get("errors") or []),
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def collect_evidence_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        evidence = collect_order_evidence(db, state["order_id"], dispute=dispute)
        bundle = collect_evidence_bundle(db, state["order_id"], dispute_id=state["dispute_id"])
        if dispute:
            dispute.collected_evidence = evidence
            db.commit()

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="collect_evidence",
            started_at=started,
            summary=(
                f"Aggregated telemetry, auth, fulfillment, and {len(evidence.get('post_purchase_logs', []))} "
                f"post-purchase logs (missing sources: {len(evidence.get('evidence_sources', {}).get('missing', []))})."
            ),
            details={
                "ip_match": evidence["telemetry"]["ip_matches_history"],
                "device_match": evidence["telemetry"]["device_matches_history"],
                "timeline_events": len(evidence.get("timeline", [])),
                "evidence_sources": evidence.get("evidence_sources", {}),
            },
        )
        return {
            "evidence": evidence,
            "evidence_bundle": bundle,
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def evaluate_contradictions_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        result = evaluate_contradictions(
            reason_category=state["reason_category"],
            evidence=state["evidence"],
        )
        report = ContradictionReport.model_validate(result["contradiction_report"])
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute:
            dispute.contradiction_score = result["contradiction_score"]
            dispute.risk_level = result["risk_level"]
            dispute.recommended_action = result["recommended_action"]
            dispute.proof_flags = result["proof_flags"]
            db.commit()

        triggered = sum(1 for f in result["proof_flags"] if f["contradicts_claim"])
        step_traces, legacy_trace = _append_trace(
            state,
            step_name="evaluate_contradictions",
            started_at=started,
            summary=(
                f"Computed contradiction score {result['contradiction_score']}/100 "
                f"({report.verdict_leaning}, {triggered} rule contradictions)."
            ),
            details={
                "contradiction_score": result["contradiction_score"],
                "verdict_leaning": report.verdict_leaning,
                "risk_level": result["risk_level"],
                "recommended_action": result["recommended_action"],
            },
        )
        return {
            "contradiction_report": report,
            "contradiction_score": result["contradiction_score"],
            "risk_level": result["risk_level"],
            "recommended_action": result["recommended_action"],
            "proof_flags": result["proof_flags"],
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def assess_evidence_sufficiency_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        settings = get_settings()
        report: ContradictionReport = state["contradiction_report"]
        triggered_facts = sum(1 for fc in report.fact_checks if fc.contradicts_claim)
        is_sufficient = (
            report.contradiction_score >= settings.ARBITRATION_MODERATE_CONTRADICTION_THRESHOLD
            and triggered_facts >= settings.ARBITRATION_MIN_GROUNDED_FACTS
        )
        sufficiency = "sufficient" if is_sufficient else "low_confidence"

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="assess_evidence_sufficiency",
            started_at=started,
            summary=(
                f"Evidence assessed as '{sufficiency}' "
                f"(score={report.contradiction_score:.2f}, grounded_facts={triggered_facts}, "
                f"missing_signals={len(report.missing_signals)})."
            ),
            details={
                "evidence_sufficiency": sufficiency,
                "triggered_facts": triggered_facts,
                "missing_signals": report.missing_signals,
            },
        )
        return {
            "evidence_sufficiency": sufficiency,
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def draft_rebuttal_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        low_conf = state.get("evidence_sufficiency") == "low_confidence"
        draft, source, fallback_note = generate_rebuttal_draft(
            dispute_input=state["dispute_input"],
            evidence=state.get("evidence") or {},
            contradiction_report=state["contradiction_report"],
            recommended_action=str(state.get("recommended_action", "MANUAL_REVIEW_RECOMMENDED")),
            proof_flags=list(state.get("proof_flags") or []),
            evidence_bundle=state.get("evidence_bundle"),
        )

        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute:
            dispute.rebuttal_narrative = draft.rebuttal_narrative
            dispute.rebuttal_source = source
            db.commit()

        summary = f"Drafted {'caveated ' if low_conf else ''}merchant rebuttal via '{source}'."
        if fallback_note:
            summary += f" ({fallback_note})"

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="draft_rebuttal",
            started_at=started,
            summary=summary,
            details={
                "rebuttal_source": source,
                "low_confidence_caveat": low_conf,
                "grounding_verified": draft.grounding_verified,
                "fallback_note": fallback_note,
                "char_count": len(draft.rebuttal_narrative),
            },
        )
        return {
            "rebuttal_draft": draft,
            "rebuttal_narrative": draft.rebuttal_narrative,
            "rebuttal_source": source,
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def verify_grounding_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        draft: RebuttalDraft = state["rebuttal_draft"]
        evidence = state.get("evidence") or {}
        verified_draft, grounding_score, pruned_claims = verify_rebuttal_grounding(draft, evidence)

        errors = list(state.get("errors") or [])
        if pruned_claims:
            errors.append(
                f"verify_grounding pruned {len(pruned_claims)} unverified claim(s): {pruned_claims}"
            )
            dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
            if dispute:
                dispute.rebuttal_narrative = verified_draft.rebuttal_narrative
                db.commit()

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="verify_grounding",
            started_at=started,
            summary=(
                f"Verified rebuttal grounding (grounding_score={grounding_score:.2f}, "
                f"pruned_claims={len(pruned_claims)})."
            ),
            details={
                "grounding_score": grounding_score,
                "pruned_claims": pruned_claims,
                "unverified_gaps": verified_draft.unverified_gaps,
            },
        )
        return {
            "rebuttal_draft": verified_draft,
            "rebuttal_narrative": verified_draft.rebuttal_narrative,
            "errors": errors,
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
        }

    def compile_packet_node(state: ArbitrationState) -> ArbitrationState:
        started = _now_iso()
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == state["dispute_id"]).first()
        if dispute is None:
            raise ValueError(f"Dispute '{state['dispute_id']}' not found")

        step_traces, legacy_trace = _append_trace(
            state,
            step_name="compile_packet",
            started_at=started,
            summary="Compiled chronological timeline, contradiction report, rebuttal draft, and JSON manifest.",
            details={"packet_id": f"PKT-{dispute.dispute_id}"},
        )
        dispute.agent_trace = legacy_trace
        dispute.status = "packet_ready"
        manifest = build_packet_manifest(
            dispute,
            report=state.get("contradiction_report"),
            draft=state.get("rebuttal_draft"),
        )
        dispute.packet_manifest = manifest
        db.commit()
        db.refresh(dispute)

        packet = RepresentmentPacket(
            packet_id=manifest["packet_id"],
            dispute_id=dispute.dispute_id,
            order_id=dispute.order_id,
            generated_at=manifest["generated_at"],
            contradiction_report=state["contradiction_report"],
            rebuttal_draft=state["rebuttal_draft"],
            evidence_timeline=(state.get("evidence") or {}).get("timeline", []),
            json_manifest=manifest,
            pdf_path_or_url=f"/api/v1/disputes/{dispute.dispute_id}/packet/pdf",
        )

        return {
            "representment_packet": packet,
            "packet_manifest": manifest,
            "step_traces": step_traces,
            "agent_trace": legacy_trace,
            "status": "packet_ready",
        }

    return {
        "ingest_dispute_node": ingest_dispute_node,
        "collect_evidence_node": collect_evidence_node,
        "evaluate_contradictions_node": evaluate_contradictions_node,
        "assess_evidence_sufficiency_node": assess_evidence_sufficiency_node,
        "draft_rebuttal_node": draft_rebuttal_node,
        "verify_grounding_node": verify_grounding_node,
        "compile_packet_node": compile_packet_node,
    }
