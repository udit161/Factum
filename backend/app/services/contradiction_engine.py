"""Deterministic Contradiction Analysis Engine.

Evaluates hard-fact rules against aggregated order evidence BEFORE any LLM call
to produce:
- A typed `ContradictionReport` (`contradiction_score` 0.0-1.0, `verdict_leaning`,
  `fact_checks: list[FactCheckItem]`, `contradiction_highlights`, `missing_signals`)
- Backwards-compatible 0-100 score + `proof_flags` for API/DB persistence.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.config import get_settings
from app.schemas.dispute import ContradictionReport, EvidenceBundle, FactCheckItem


def _make_flag(
    rule_id: str,
    category: str,
    severity: str,
    contradicts_claim: bool,
    weight: int,
    summary: str,
    evidence_refs: List[str],
) -> Dict[str, Any]:
    return {
        "rule_id": rule_id,
        "category": category,
        "severity": severity,
        "contradicts_claim": contradicts_claim,
        "weight": weight,
        "summary": summary,
        "evidence_refs": evidence_refs,
    }


def _normalize_reason(reason_category: str) -> str:
    rc = reason_category.strip().lower()
    if rc in {"unauthorized", "fraud", "unrecognized", "10.4"}:
        return "unauthorized"
    if rc in {"item_not_received", "not_delivered", "goods_not_received", "13.1"}:
        return "item_not_received"
    return rc


def _evidence_to_dict(evidence: Dict[str, Any] | EvidenceBundle) -> Dict[str, Any]:
    if isinstance(evidence, EvidenceBundle):
        baselines = evidence.historical_session_baselines or {}
        return {
            "telemetry": {
                "checkout_ip": evidence.checkout_ip,
                "checkout_location": evidence.checkout_geo,
                "device_fingerprint": evidence.device_fingerprint,
                "historical_ips": evidence.historical_ips,
                "historical_devices": evidence.historical_devices,
                "ip_matches_history": baselines.get(
                    "ip_matches_history", evidence.checkout_ip in evidence.historical_ips
                ),
                "device_matches_history": baselines.get(
                    "device_matches_history", evidence.device_fingerprint in evidence.historical_devices
                ),
            },
            "authentication": {
                "otp_verified": evidence.otp_verified,
                "three_ds_status": evidence.three_ds_status,
                "avs_result": evidence.avs_result,
                "cvv_match": evidence.cvv_match,
                "billing_shipping_match": baselines.get("billing_shipping_match", False),
            },
            "fulfillment": {
                "shipping_address": (evidence.delivery_proof or {}).get("shipping_address", ""),
                "courier_name": (evidence.delivery_proof or {}).get("courier_name", ""),
                "tracking_number": (evidence.delivery_proof or {}).get("tracking_number", ""),
                "delivery_status": evidence.delivery_status,
                "delivered_at": evidence.delivered_at,
                "delivery_proof": evidence.delivery_proof,
            },
            "post_purchase_logs": evidence.post_purchase_usage_logs,
        }
    return evidence


def _detect_missing_signals(evidence: Dict[str, Any]) -> List[str]:
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})
    post_logs = evidence.get("post_purchase_logs", [])
    delivery_proof = fulfillment.get("delivery_proof", {})

    missing: List[str] = []
    if not telemetry.get("checkout_ip"):
        missing.append("missing_checkout_ip")
    if not telemetry.get("device_fingerprint"):
        missing.append("missing_device_fingerprint")
    if not telemetry.get("historical_ips") and not telemetry.get("historical_devices"):
        missing.append("missing_historical_session_baseline")
    if not auth.get("otp_verified") and str(auth.get("three_ds_status", "")).lower() in {"", "not_enrolled"}:
        missing.append("missing_otp_or_3ds_log")
    if not fulfillment.get("tracking_number"):
        missing.append("missing_courier_tracking")
    if not fulfillment.get("delivered_at"):
        missing.append("missing_delivery_timestamp")
    if not (delivery_proof.get("signed_by") or delivery_proof.get("photo_url") or delivery_proof.get("gps_coords")):
        missing.append("missing_pod_signature_or_gps")
    if not post_logs:
        missing.append("missing_post_purchase_usage_logs")
    return missing


def evaluate_contradictions(
    reason_category: str,
    evidence: Dict[str, Any] | EvidenceBundle,
) -> Dict[str, Any]:
    """Run deterministic rule checks and compute contradiction score + proof flags."""
    ev = _evidence_to_dict(evidence)
    normalized_reason = _normalize_reason(reason_category)

    telemetry = ev.get("telemetry", {})
    auth = ev.get("authentication", {})
    fulfillment = ev.get("fulfillment", {})
    post_logs = ev.get("post_purchase_logs", [])
    delivery_proof = fulfillment.get("delivery_proof", {})

    flags: List[Dict[str, Any]] = []

    ip_match = bool(telemetry.get("ip_matches_history"))
    device_match = bool(telemetry.get("device_matches_history"))
    otp_verified = bool(auth.get("otp_verified"))
    three_ds_status = str(auth.get("three_ds_status", "")).lower()
    three_ds_passed = three_ds_status in {"authenticated", "3ds2_verified", "frictionless_pass", "challenge_pass"}
    avs_match = str(auth.get("avs_result", "")).lower() in {"y", "m", "match", "full_match"}
    cvv_match = bool(auth.get("cvv_match"))

    delivered = (
        str(fulfillment.get("delivery_status", "")).lower() == "delivered"
        and bool(fulfillment.get("delivered_at"))
        and bool(fulfillment.get("tracking_number"))
    )
    has_signature_or_photo = bool(
        delivery_proof.get("signed_by") or delivery_proof.get("photo_url") or delivery_proof.get("gps_coords")
    )

    matching_post_logs = [
        log
        for log in post_logs
        if log.get("ip") in (telemetry.get("historical_ips") or [telemetry.get("checkout_ip")])
        or log.get("device_fingerprint")
        in (telemetry.get("historical_devices") or [telemetry.get("device_fingerprint")])
    ]

    if normalized_reason == "unauthorized":
        # Rule 1: Historical IP/geo match
        flags.append(
            _make_flag(
                rule_id="RULE_IP_HISTORY_MATCH",
                category="Network Telemetry",
                severity="high" if ip_match else "info",
                contradicts_claim=ip_match,
                weight=22 if ip_match else 0,
                summary=(
                    f"Checkout IP {telemetry.get('checkout_ip')} ({telemetry.get('checkout_location')}) "
                    "matches cardholder's previously trusted historical sessions."
                    if ip_match
                    else f"Checkout IP {telemetry.get('checkout_ip')} has no prior match in customer history."
                ),
                evidence_refs=["telemetry.checkout_ip", "telemetry.historical_ips"],
            )
        )

        # Rule 2: Device fingerprint match
        flags.append(
            _make_flag(
                rule_id="RULE_DEVICE_FINGERPRINT_MATCH",
                category="Device Intelligence",
                severity="high" if device_match else "info",
                contradicts_claim=device_match,
                weight=23 if device_match else 0,
                summary=(
                    f"Device fingerprint {telemetry.get('device_fingerprint')} matches previously authenticated customer device."
                    if device_match
                    else f"Device fingerprint {telemetry.get('device_fingerprint')} is unrecognized."
                ),
                evidence_refs=["telemetry.device_fingerprint", "telemetry.historical_devices"],
            )
        )

        # Rule 3: OTP / 3DS2 strong customer authentication
        auth_strong = otp_verified or three_ds_passed
        flags.append(
            _make_flag(
                rule_id="RULE_STRONG_AUTH_3DS_OTP",
                category="Strong Customer Auth",
                severity="critical" if auth_strong else "info",
                contradicts_claim=auth_strong,
                weight=30 if (otp_verified and three_ds_passed) else (24 if auth_strong else 0),
                summary=(
                    f"Transaction passed strong authentication (OTP={otp_verified}, 3DS={auth.get('three_ds_status')}, "
                    f"AVS={auth.get('avs_result')}, CVV={cvv_match})."
                    if auth_strong
                    else f"No OTP or 3DS2 verification recorded (OTP={otp_verified}, 3DS={auth.get('three_ds_status')})."
                ),
                evidence_refs=["authentication.otp_verified", "authentication.three_ds_status"],
            )
        )

        # Rule 4: Post-purchase digital/app usage or verified delivery to cardholder address
        has_usage_or_verified_delivery = len(post_logs) > 0 or (delivered and avs_match)
        flags.append(
            _make_flag(
                rule_id="RULE_POST_PURCHASE_USAGE",
                category="Post-Purchase Activity",
                severity="high" if matching_post_logs else ("medium" if has_usage_or_verified_delivery else "info"),
                contradicts_claim=has_usage_or_verified_delivery,
                weight=25 if matching_post_logs else (18 if len(post_logs) > 0 else (15 if delivered and avs_match else 0)),
                summary=(
                    f"Recorded {len(post_logs)} post-purchase usage/login event(s) ({len(matching_post_logs)} from known IP/device)"
                    + (f" and verified delivery to {fulfillment.get('shipping_address')}." if delivered else ".")
                    if has_usage_or_verified_delivery
                    else "No post-purchase digital/app usage logs or verified delivery recorded."
                ),
                evidence_refs=["post_purchase_logs", "fulfillment.shipping_address"],
            )
        )

    elif normalized_reason == "item_not_received":
        # Rule 1: Carrier delivery confirmation with timestamp and tracking ID
        flags.append(
            _make_flag(
                rule_id="RULE_CARRIER_DELIVERY_CONFIRMED",
                category="Logistics & Fulfillment",
                severity="critical" if delivered else "info",
                contradicts_claim=delivered,
                weight=40 if delivered else 0,
                summary=(
                    f"{fulfillment.get('courier_name')} tracking {fulfillment.get('tracking_number')} "
                    f"confirms delivery on {fulfillment.get('delivered_at')} to {fulfillment.get('shipping_address')}."
                    if delivered
                    else f"Carrier delivery is not confirmed with tracking+timestamp (status: {fulfillment.get('delivery_status')})."
                ),
                evidence_refs=["fulfillment.tracking_number", "fulfillment.delivered_at"],
            )
        )

        # Rule 2: Signature / GPS / Photo proof of delivery
        flags.append(
            _make_flag(
                rule_id="RULE_POD_SIGNATURE_GPS",
                category="Proof of Delivery",
                severity="high" if has_signature_or_photo else "info",
                contradicts_claim=has_signature_or_photo,
                weight=25 if has_signature_or_photo else 0,
                summary=(
                    f"Courier captured proof of delivery: signed_by='{delivery_proof.get('signed_by', 'n/a')}', "
                    f"GPS='{delivery_proof.get('gps_coords', 'n/a')}'."
                    if has_signature_or_photo
                    else "No recipient signature, GPS drop-off, or photo POD attached."
                ),
                evidence_refs=["fulfillment.delivery_proof"],
            )
        )

        # Rule 3: Post-delivery app/product activation or usage
        has_usage = len(post_logs) > 0
        flags.append(
            _make_flag(
                rule_id="RULE_POST_DELIVERY_PRODUCT_USAGE",
                category="Post-Purchase Activity",
                severity="high" if has_usage else "info",
                contradicts_claim=has_usage,
                weight=25 if has_usage else 0,
                summary=(
                    f"Customer account logged {len(post_logs)} post-purchase/post-delivery usage event(s), "
                    "indicating possession and active use of the purchased item."
                    if has_usage
                    else "No post-delivery product usage or activation logs found."
                ),
                evidence_refs=["post_purchase_logs"],
            )
        )

        # Rule 4: AVS & identity match
        id_verified = avs_match or ip_match or otp_verified
        flags.append(
            _make_flag(
                rule_id="RULE_BILLING_SHIPPING_ALIGNMENT",
                category="Identity Verification",
                severity="medium" if id_verified else "info",
                contradicts_claim=id_verified,
                weight=10 if id_verified else 0,
                summary=(
                    f"Checkout identity verified (AVS={auth.get('avs_result')}, OTP={otp_verified}, IP match={ip_match})."
                    if id_verified
                    else "Checkout identity signals are weak or unverified."
                ),
                evidence_refs=["authentication.avs_result", "telemetry.ip_matches_history"],
            )
        )

    else:
        auth_ok = otp_verified or three_ds_passed or ip_match
        flags.append(
            _make_flag(
                rule_id="RULE_GENERAL_IDENTITY_MATCH",
                category="Identity Verification",
                severity="medium" if auth_ok else "info",
                contradicts_claim=auth_ok,
                weight=30 if auth_ok else 0,
                summary="Customer identity and session telemetry verified at checkout." if auth_ok else "Limited identity telemetry.",
                evidence_refs=["telemetry", "authentication"],
            )
        )
        flags.append(
            _make_flag(
                rule_id="RULE_GENERAL_FULFILLMENT",
                category="Logistics & Fulfillment",
                severity="medium" if delivered else "info",
                contradicts_claim=delivered,
                weight=30 if delivered else 0,
                summary="Order fulfillment and delivery confirmed." if delivered else "Delivery not yet confirmed.",
                evidence_refs=["fulfillment"],
            )
        )
        flags.append(
            _make_flag(
                rule_id="RULE_GENERAL_USAGE",
                category="Post-Purchase Activity",
                severity="medium" if post_logs else "info",
                contradicts_claim=bool(post_logs),
                weight=20 if post_logs else 0,
                summary=f"Found {len(post_logs)} post-purchase usage logs." if post_logs else "No post-purchase usage logs.",
                evidence_refs=["post_purchase_logs"],
            )
        )

    # Friendly-fraud / policy & usage continuity cross-check
    friendly_fraud_continuity = (
        len(matching_post_logs) > 0 and (otp_verified or three_ds_passed or delivered)
    )
    if friendly_fraud_continuity:
        flags.append(
            _make_flag(
                rule_id="RULE_FRIENDLY_FRAUD_CONTINUITY",
                category="Friendly-Fraud Pattern",
                severity="high",
                contradicts_claim=True,
                weight=10,
                summary=(
                    "Active post-purchase usage from the customer's historical IP/device combined with "
                    "verified authentication/delivery indicates high-confidence friendly fraud."
                ),
                evidence_refs=["post_purchase_logs", "telemetry", "authentication"],
            )
        )

    score = min(100, sum(flag["weight"] for flag in flags if flag["contradicts_claim"]))
    score_norm = round(score / 100.0, 4)
    missing_signals = _detect_missing_signals(ev)

    settings = get_settings()
    if score_norm >= settings.ARBITRATION_HIGH_CONTRADICTION_THRESHOLD:
        risk_level = "HIGH_CONTRADICTION"
        recommended_action = "SUBMIT_REPRESENTMENT"
        verdict_leaning = "strong_rebuttal"
    elif score_norm >= settings.ARBITRATION_MODERATE_CONTRADICTION_THRESHOLD:
        risk_level = "MODERATE_CONTRADICTION"
        recommended_action = "MANUAL_REVIEW_RECOMMENDED"
        verdict_leaning = "moderate_rebuttal"
    else:
        risk_level = "LOW_CONTRADICTION"
        recommended_action = "ACCEPT_OR_ESCALATE"
        verdict_leaning = "insufficient_evidence" if len(missing_signals) >= 4 else "weak_defense"

    fact_checks = [
        FactCheckItem(
            rule_id=f["rule_id"],
            label=f["category"],
            passed=f["contradicts_claim"],
            evidence_summary=f["summary"],
            contradicts_claim=f["contradicts_claim"],
            weight=round(f["weight"] / 100.0, 2),
        )
        for f in flags
    ]

    report = ContradictionReport(
        contradiction_score=score_norm,
        verdict_leaning=verdict_leaning,
        fact_checks=fact_checks,
        contradiction_highlights=[f["summary"] for f in flags if f["contradicts_claim"]],
        missing_signals=missing_signals,
    )

    return {
        "contradiction_score": score,
        "risk_level": risk_level,
        "recommended_action": recommended_action,
        "verdict_leaning": verdict_leaning,
        "missing_signals": missing_signals,
        "proof_flags": flags,
        "contradiction_report": report.model_dump(),
    }


def build_contradiction_report(
    reason_category: str,
    evidence: Dict[str, Any] | EvidenceBundle,
) -> ContradictionReport:
    """Return a typed `ContradictionReport` (0.0-1.0) from deterministic rule checks."""
    result = evaluate_contradictions(reason_category, evidence)
    return ContradictionReport.model_validate(result["contradiction_report"])
