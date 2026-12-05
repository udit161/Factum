"""Deterministic Contradiction Analysis Engine.

Evaluates hard-fact rules against aggregated order evidence and the buyer's dispute reason
to produce an explainable contradiction_score (0-100) and structured proof flags.
"""

from __future__ import annotations

from typing import Any, Dict, List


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


def evaluate_contradictions(
    reason_category: str,
    evidence: Dict[str, Any],
) -> Dict[str, Any]:
    """Run deterministic rule checks and compute contradiction score + proof flags."""
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})
    post_logs = evidence.get("post_purchase_logs", [])
    delivery_proof = fulfillment.get("delivery_proof", {})

    flags: List[Dict[str, Any]] = []

    ip_match = bool(telemetry.get("ip_matches_history"))
    device_match = bool(telemetry.get("device_matches_history"))
    otp_verified = bool(auth.get("otp_verified"))
    three_ds_status = str(auth.get("three_ds_status", "")).lower()
    three_ds_passed = three_ds_status in {"authenticated", "3ds2_verified", "frictionless_pass", "challenge_pass"}
    avs_match = str(auth.get("avs_result", "")).lower() in {"y", "m", "match", "full_match"}
    cvv_match = bool(auth.get("cvv_match"))

    delivered = str(fulfillment.get("delivery_status", "")).lower() == "delivered" and bool(
        fulfillment.get("delivered_at")
    )
    has_signature_or_photo = bool(delivery_proof.get("signed_by") or delivery_proof.get("photo_url") or delivery_proof.get("gps_coords"))

    matching_post_logs = [
        log
        for log in post_logs
        if log.get("ip") in (telemetry.get("historical_ips") or [telemetry.get("checkout_ip")])
        or log.get("device_fingerprint")
        in (telemetry.get("historical_devices") or [telemetry.get("device_fingerprint")])
    ]

    if reason_category == "unauthorized":
        # Rule 1: Historical IP match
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

        # Rule 4: Post-purchase digital/app usage from customer IP/device
        has_usage = len(post_logs) > 0
        flags.append(
            _make_flag(
                rule_id="RULE_POST_PURCHASE_USAGE",
                category="Post-Purchase Activity",
                severity="high" if matching_post_logs else ("medium" if has_usage else "info"),
                contradicts_claim=has_usage,
                weight=25 if matching_post_logs else (15 if has_usage else 0),
                summary=(
                    f"Recorded {len(post_logs)} post-purchase usage/login event(s), with {len(matching_post_logs)} "
                    "originating from the cardholder's known IP/device."
                    if has_usage
                    else "No post-purchase digital/app usage logs recorded."
                ),
                evidence_refs=["post_purchase_logs"],
            )
        )

    elif reason_category == "item_not_received":
        # Rule 1: Carrier delivery confirmation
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
                    else f"Carrier delivery is not confirmed (status: {fulfillment.get('delivery_status')})."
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
        # Generic fallback rules for other reason codes (e.g. not_as_described)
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

    score = min(100, sum(flag["weight"] for flag in flags if flag["contradicts_claim"]))

    if score >= 70:
        risk_level = "HIGH_CONTRADICTION"
        recommended_action = "SUBMIT_REPRESENTMENT"
    elif score >= 40:
        risk_level = "MODERATE_CONTRADICTION"
        recommended_action = "MANUAL_REVIEW_RECOMMENDED"
    else:
        risk_level = "LOW_CONTRADICTION"
        recommended_action = "ACCEPT_OR_ESCALATE"

    return {
        "contradiction_score": score,
        "risk_level": risk_level,
        "recommended_action": recommended_action,
        "proof_flags": flags,
    }
