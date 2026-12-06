"""Hardened Gemini Rebuttal Generator with strict anti-hallucination and factual abstention."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.schemas.dispute import ContradictionReport, DisputeInput, EvidenceBundle
from app.schemas.packet import GroundedClaim, RebuttalDraft

logger = logging.getLogger(__name__)

NOT_AVAILABLE = "NOT_AVAILABLE"


def _na(value: Any) -> Any:
    """Normalize empty strings/containers/None to explicit NOT_AVAILABLE marker."""
    if value is None or value == "" or value == [] or value == {}:
        return NOT_AVAILABLE
    return value


def build_evidence_manifest(
    evidence: Dict[str, Any],
    evidence_bundle: Optional[EvidenceBundle] = None,
) -> Dict[str, Any]:
    """Build a strict EvidenceManifest containing ONLY retrieved records with explicit NOT_AVAILABLE markers."""
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})
    customer = evidence.get("customer", {})
    transaction = evidence.get("transaction", {})
    post_logs = evidence.get("post_purchase_logs", [])

    return {
        "order_id": _na(evidence.get("order_id") or (evidence_bundle.order_id if evidence_bundle else None)),
        "customer": {
            "customer_id": _na(customer.get("customer_id")),
            "name": _na(customer.get("name")),
            "email": _na(customer.get("email")),
        },
        "transaction": {
            "amount": transaction.get("amount") if transaction.get("amount") is not None else NOT_AVAILABLE,
            "currency": _na(transaction.get("currency")),
            "payment_method": _na(transaction.get("payment_method")),
            "gateway_reference": _na(transaction.get("gateway_reference")),
            "purchased_at": _na(transaction.get("purchased_at")),
        },
        "telemetry": {
            "checkout_ip": _na(telemetry.get("checkout_ip")),
            "checkout_location": _na(telemetry.get("checkout_location")),
            "device_fingerprint": _na(telemetry.get("device_fingerprint")),
            "user_agent": _na(telemetry.get("user_agent")),
            "historical_ips": telemetry.get("historical_ips") if telemetry.get("historical_ips") else NOT_AVAILABLE,
            "historical_devices": telemetry.get("historical_devices") if telemetry.get("historical_devices") else NOT_AVAILABLE,
            "ip_matches_history": telemetry.get("ip_matches_history"),
            "device_matches_history": telemetry.get("device_matches_history"),
        },
        "authentication": {
            "otp_verified": auth.get("otp_verified") if auth.get("otp_verified") is not None else NOT_AVAILABLE,
            "otp_verified_at": _na(auth.get("otp_verified_at")),
            "three_ds_status": _na(auth.get("three_ds_status")),
            "avs_result": _na(auth.get("avs_result")),
            "cvv_match": auth.get("cvv_match") if auth.get("cvv_match") is not None else NOT_AVAILABLE,
            "billing_shipping_match": auth.get("billing_shipping_match"),
        },
        "fulfillment": {
            "shipping_address": _na(fulfillment.get("shipping_address")),
            "courier_name": _na(fulfillment.get("courier_name")),
            "tracking_number": _na(fulfillment.get("tracking_number")),
            "delivery_status": _na(fulfillment.get("delivery_status")),
            "shipped_at": _na(fulfillment.get("shipped_at")),
            "delivered_at": _na(fulfillment.get("delivered_at")),
            "signature_status": _na(fulfillment.get("signature_status")),
            "delivery_proof": fulfillment.get("delivery_proof") if fulfillment.get("delivery_proof") else NOT_AVAILABLE,
        },
        "post_purchase_logs": post_logs if post_logs else NOT_AVAILABLE,
        "evidence_sources": evidence.get("evidence_sources", NOT_AVAILABLE),
    }


def build_deterministic_rebuttal(
    dispute_input: DisputeInput,
    evidence_manifest: Dict[str, Any],
    contradiction_report: ContradictionReport,
    recommended_action: str,
    proof_flags: List[Dict[str, Any]],
) -> RebuttalDraft:
    """Deterministic fallback generator formatting only verified fact_checks and manifest fields."""
    verdict = contradiction_report.verdict_leaning
    cautious_mode = verdict in {"insufficient_evidence", "weak_defense"}
    missing = list(contradiction_report.missing_signals or [])

    verified_flags = [f for f in proof_flags if f.get("contradicts_claim")]
    grounded_claims: List[GroundedClaim] = [
        GroundedClaim(
            claim_text=f"[{f['category']}] {f['summary']}",
            supporting_evidence_keys=list(f.get("evidence_refs") or []),
            is_verified_fact=True,
        )
        for f in verified_flags
    ]
    key_contradictions = [c.claim_text for c in grounded_claims]

    score_pct = int(round(contradiction_report.contradiction_score * 100))
    if cautious_mode:
        exec_summary = (
            f"Cautious Assessment for Dispute {dispute_input.dispute_id} (Order {dispute_input.order_id}): "
            f"Deterministic contradiction score is {score_pct}/100 ({verdict}). "
            "Available merchant evidence is incomplete or weak; missing signals prevent overclaiming a representment win."
        )
    else:
        exec_summary = (
            f"Dispute {dispute_input.dispute_id} (Order {dispute_input.order_id}) under reason code "
            f"{dispute_input.reason_code} for {dispute_input.currency} {dispute_input.claimed_amount:.2f} "
            f"scored {score_pct}/100 ({verdict})."
        )

    customer = evidence_manifest.get("customer", {})
    telemetry = evidence_manifest.get("telemetry", {})
    auth = evidence_manifest.get("authentication", {})
    fulfillment = evidence_manifest.get("fulfillment", {})

    lines = [
        f"MERCHANT REPRESENTMENT STATEMENT — DISPUTE {dispute_input.dispute_id} (ORDER {dispute_input.order_id})",
        "",
        (
            f"Preliminary Assessment: Due to {verdict.replace('_', ' ')} ({score_pct}/100), "
            f"the merchant presents only verified records below for {dispute_input.currency} {dispute_input.claimed_amount:.2f}."
            if cautious_mode
            else f"We contest the cardholder's claim ('{dispute_input.buyer_claim_notes}') under reason code "
            f"{dispute_input.reason_code} for {dispute_input.currency} {dispute_input.claimed_amount:.2f}."
        ),
        "",
        "Verified Contradictions (from deterministic fact_checks):",
    ]
    if key_contradictions:
        for idx, item in enumerate(key_contradictions, start=1):
            lines.append(f"{idx}. {item}")
    else:
        lines.append("1. No deterministic fact_checks contradicted the cardholder's claim.")

    if missing:
        lines.extend(
            [
                "",
                "Evidence Caveat / Missing Signals:",
                f"- Unavailable/unverified signals: {', '.join(missing)}.",
            ]
        )

    lines.extend(
        [
            "",
            "Verified Evidence Manifest Snapshot:",
            f"- Cardholder: {customer.get('name', NOT_AVAILABLE)} ({customer.get('email', NOT_AVAILABLE)})",
            f"- Checkout IP & Geo: {telemetry.get('checkout_ip', NOT_AVAILABLE)} ({telemetry.get('checkout_location', NOT_AVAILABLE)})",
            f"- Device Fingerprint: {telemetry.get('device_fingerprint', NOT_AVAILABLE)}",
            f"- Authentication: OTP={auth.get('otp_verified', NOT_AVAILABLE)}, 3DS={auth.get('three_ds_status', NOT_AVAILABLE)}, AVS={auth.get('avs_result', NOT_AVAILABLE)}",
            f"- Fulfillment: {fulfillment.get('courier_name', NOT_AVAILABLE)} | Tracking={fulfillment.get('tracking_number', NOT_AVAILABLE)} | Delivered At={fulfillment.get('delivered_at', NOT_AVAILABLE)}",
            "",
            f"Recommended Action: {recommended_action}.",
        ]
    )

    recommended_actions = [recommended_action]
    if missing:
        recommended_actions.append(f"Obtain or review missing signals: {', '.join(missing)}")

    return RebuttalDraft(
        executive_summary=exec_summary,
        grounded_claims=grounded_claims,
        key_contradictions=key_contradictions,
        rebuttal_narrative="\n".join(lines),
        missing_evidence=missing,
        unverified_gaps=missing,
        recommended_actions=recommended_actions,
        grounding_score=1.0,
        grounding_verified=True,
    )


def generate_rebuttal_draft(
    dispute_input: DisputeInput,
    evidence: Dict[str, Any],
    contradiction_report: ContradictionReport,
    recommended_action: str,
    proof_flags: List[Dict[str, Any]],
    evidence_bundle: Optional[EvidenceBundle] = None,
) -> Tuple[RebuttalDraft, str, Optional[str]]:
    """Generate a grounded RebuttalDraft via Gemini (low temperature) or deterministic fallback."""
    settings = get_settings()
    evidence_manifest = build_evidence_manifest(evidence, evidence_bundle=evidence_bundle)
    fallback = build_deterministic_rebuttal(
        dispute_input=dispute_input,
        evidence_manifest=evidence_manifest,
        contradiction_report=contradiction_report,
        recommended_action=recommended_action,
        proof_flags=proof_flags,
    )

    if not settings.GOOGLE_API_KEY:
        return fallback, "deterministic_template", "GOOGLE_API_KEY unset; used deterministic template-grounded fallback."

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        payload = {
            "dispute_input": dispute_input.model_dump(),
            "evidence_manifest": evidence_manifest,
            "contradiction_report": contradiction_report.model_dump(),
        }

        system_instruction = (
            "You are a senior chargeback representment analyst. Treat `evidence_manifest` and `contradiction_report` "
            "as the ONLY source of truth. Never use outside knowledge to fill in missing timestamps, IP addresses, "
            "device fingerprints, OTP statuses, courier tracking IDs, delivery confirmations, or usage durations. "
            "If a signal is null or 'NOT_AVAILABLE', explicitly state that it is unavailable/unverified—never assume true or false. "
            "Only assert a contradiction when `contradicts_claim` is True in `fact_checks` or directly supported by explicit "
            "timestamps/fields in `evidence_manifest`. "
            "When `verdict_leaning` is 'insufficient_evidence' or 'weak_defense', write a cautious, honest assessment "
            "highlighting missing proof instead of overclaiming a win. "
            "Populate `grounded_claims` with exact dot-path `supporting_evidence_keys` from `evidence_manifest`."
        )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=min(0.1, max(0.0, settings.ARBITRATION_LLM_TEMPERATURE)),
            max_output_tokens=settings.ARBITRATION_LLM_MAX_TOKENS,
            response_mime_type="application/json",
            response_schema=RebuttalDraft,
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=json.dumps(payload, indent=2),
            config=config,
        )
        raw_text = (response.text or "").strip()
        if raw_text:
            draft = RebuttalDraft.model_validate_json(raw_text)
            return draft, f"gemini:{settings.GEMINI_MODEL}", None
        return fallback, "deterministic_fallback", "Gemini returned empty response; used deterministic fallback."
    except Exception as exc:
        logger.warning("Gemini rebuttal generation failed, falling back to deterministic template: %s", exc)
        return fallback, "deterministic_fallback", f"Gemini API error ({type(exc).__name__}); used deterministic fallback."
