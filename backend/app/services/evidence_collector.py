"""Multi-source Evidence Collection Service.

Aggregates order/payment records, authentication & security proofs, device & network
telemetry, fulfillment & delivery proofs, and post-purchase usage logs for a given
`order_id` and `dispute_id`. Normalizes all timestamps to ISO-8601 UTC and explicitly
tracks which evidence sources were found vs. missing so downstream nodes never guess.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db.models import DisputeCase, GatewayConnector, OrderRecord
from app.schemas.dispute import EvidenceBundle
from app.services.gateway_adapters import get_gateway_adapter


def normalize_utc_iso(value: datetime | str | None) -> Optional[str]:
    """Normalize a datetime or ISO string into canonical ISO-8601 UTC (`...Z`)."""
    if value is None:
        return None
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return raw
        dt = parsed
    else:
        dt = value

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def classify_reason_category(reason_code: str, buyer_claim: str = "") -> str:
    """Normalize gateway/card-network reason codes into canonical dispute categories."""
    text = f"{reason_code} {buyer_claim}".lower()
    if any(k in text for k in ["10.4", "unauthorized", "fraud", "unrecognized", "stolen"]):
        return "unauthorized"
    if any(k in text for k in ["13.1", "not_received", "not received", "non-receipt", "never arrived"]):
        return "item_not_received"
    if any(k in text for k in ["13.3", "not_as_described", "defective", "damaged"]):
        return "not_as_described"
    return "other"


def _evaluate_evidence_sources(
    order: OrderRecord,
    gateway: Optional[GatewayConnector],
    post_logs: List[Dict[str, Any]],
) -> Dict[str, List[str]]:
    """Explicitly record which evidence sources were found vs. missing."""
    found: List[str] = ["order_payment_record"]
    missing: List[str] = []

    if gateway is not None:
        found.append("gateway_connector")
    else:
        missing.append("gateway_connector")

    if order.otp_verified or (order.three_ds_status and order.three_ds_status != "not_enrolled"):
        found.append("authentication_security_proof")
    else:
        missing.append("authentication_security_proof")

    if order.checkout_ip and order.device_fingerprint:
        found.append("device_network_telemetry")
    else:
        missing.append("device_network_telemetry")

    if order.historical_ips or order.historical_devices:
        found.append("historical_session_baseline")
    else:
        missing.append("historical_session_baseline")

    if order.tracking_number or order.delivered_at or (order.delivery_proof or {}):
        found.append("fulfillment_delivery_proof")
    else:
        missing.append("fulfillment_delivery_proof")

    if post_logs:
        found.append("post_purchase_usage_logs")
    else:
        missing.append("post_purchase_usage_logs")

    return {"found": found, "missing": missing}


def collect_order_evidence(
    db: Session,
    order_id: str,
    dispute: DisputeCase | None = None,
    dispute_id: str | None = None,
) -> Dict[str, Any]:
    """Aggregate all structured evidence tied to `order_id` (and optional `dispute_id`)."""
    order = db.query(OrderRecord).filter(OrderRecord.order_id == order_id).first()
    if order is None:
        raise ValueError(f"Order '{order_id}' not found in monitored records")

    if dispute is None and dispute_id:
        dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()

    gateway = db.query(GatewayConnector).filter(GatewayConnector.id == order.gateway_id).first()
    gateway_metadata: Dict[str, Any] = {}
    if gateway is not None:
        try:
            gateway_metadata = get_gateway_adapter(gateway.provider).fetch_order_metadata(gateway, order.order_id)
        except Exception:
            gateway_metadata = {"source": "adapter_error"}
    delivery_proof = order.delivery_proof or {}

    ip_match = order.checkout_ip in (order.historical_ips or [])
    device_match = order.device_fingerprint in (order.historical_devices or [])
    billing_shipping_match = str(order.avs_result or "").lower() in {"y", "m", "match", "full_match"}

    purchased_utc = normalize_utc_iso(order.purchased_at)
    delivered_utc = normalize_utc_iso(order.delivered_at)
    shipped_utc = normalize_utc_iso(delivery_proof.get("shipped_at"))
    otp_verified_at = normalize_utc_iso(delivery_proof.get("otp_verified_at")) or (
        purchased_utc if order.otp_verified else None
    )

    normalized_post_logs: List[Dict[str, Any]] = []
    for log in order.post_purchase_logs or []:
        normalized_post_logs.append(
            {
                **log,
                "timestamp": normalize_utc_iso(log.get("timestamp")) or purchased_utc,
            }
        )

    evidence_sources = _evaluate_evidence_sources(order, gateway, normalized_post_logs)

    timeline: List[Dict[str, Any]] = [
        {
            "timestamp": purchased_utc,
            "event": "ORDER_PLACED",
            "detail": (
                f"Order {order.order_id} ({order.currency} {order.amount:.2f}) placed from "
                f"IP {order.checkout_ip} ({order.checkout_location}), device {order.device_fingerprint}."
            ),
        },
        {
            "timestamp": otp_verified_at or purchased_utc,
            "event": "AUTH_VERIFICATION",
            "detail": (
                f"OTP verified={order.otp_verified}, 3DS={order.three_ds_status}, "
                f"AVS={order.avs_result}, CVV match={order.cvv_match}."
            ),
        },
    ]

    if shipped_utc:
        timeline.append(
            {
                "timestamp": shipped_utc,
                "event": "ORDER_SHIPPED",
                "detail": f"Dispatched via {order.courier_name} (tracking {order.tracking_number}).",
            }
        )

    if delivered_utc:
        timeline.append(
            {
                "timestamp": delivered_utc,
                "event": "COURIER_DELIVERED",
                "detail": (
                    f"{order.courier_name} tracking {order.tracking_number} marked '{order.delivery_status}' "
                    f"at {order.shipping_address}."
                ),
            }
        )

    for log in normalized_post_logs:
        timeline.append(
            {
                "timestamp": log["timestamp"],
                "event": f"POST_PURCHASE_{str(log.get('event_type', 'ACTIVITY')).upper()}",
                "detail": (
                    f"{log.get('detail', 'User activity recorded')} "
                    f"(IP: {log.get('ip', 'n/a')}, Device: {log.get('device_fingerprint', 'n/a')})"
                ),
            }
        )

    if dispute is not None:
        timeline.append(
            {
                "timestamp": normalize_utc_iso(dispute.disputed_at),
                "event": "CHARGEBACK_DISPUTE_FILED",
                "detail": f"Dispute {dispute.dispute_id} ({dispute.reason_code}): {dispute.buyer_claim}",
            }
        )

    timeline.sort(key=lambda item: item["timestamp"] or "")

    return {
        "order_id": order.order_id,
        "dispute_id": dispute.dispute_id if dispute else dispute_id,
        "gateway_id": order.gateway_id,
        "gateway_reference": f"{gateway.provider if gateway else 'unknown'}:{order.gateway_id}",
        "gateway_metadata": gateway_metadata,
        "evidence_sources": evidence_sources,
        "customer": {
            "customer_id": order.customer_id,
            "name": order.customer_name,
            "email": order.customer_email,
        },
        "transaction": {
            "amount": order.amount,
            "currency": order.currency,
            "payment_method": delivery_proof.get("payment_method", "card_not_present"),
            "gateway_reference": f"{gateway.provider if gateway else 'mock'}:{order.order_id}",
            "product_name": order.product_name,
            "product_type": order.product_type,
            "purchased_at": purchased_utc,
        },
        "telemetry": {
            "checkout_ip": order.checkout_ip,
            "checkout_location": order.checkout_location,
            "device_fingerprint": order.device_fingerprint,
            "user_agent": delivery_proof.get("user_agent", "Mozilla/5.0 (Verified Session)"),
            "historical_ips": order.historical_ips or [],
            "historical_devices": order.historical_devices or [],
            "ip_matches_history": ip_match,
            "device_matches_history": device_match,
        },
        "authentication": {
            "otp_verified": order.otp_verified,
            "otp_verified_at": otp_verified_at,
            "three_ds_status": order.three_ds_status,
            "avs_result": order.avs_result,
            "billing_shipping_match": billing_shipping_match,
            "cvv_match": order.cvv_match,
        },
        "fulfillment": {
            "shipping_address": order.shipping_address,
            "courier_name": order.courier_name,
            "tracking_number": order.tracking_number,
            "delivery_status": order.delivery_status,
            "shipped_at": shipped_utc,
            "delivered_at": delivered_utc,
            "signature_status": "signed" if delivery_proof.get("signed_by") else "unsigned",
            "delivery_proof": delivery_proof,
        },
        "post_purchase_logs": normalized_post_logs,
        "timeline": timeline,
    }


def collect_evidence_bundle(
    db: Session,
    order_id: str,
    dispute_id: str | None = None,
) -> EvidenceBundle:
    """Return a typed `EvidenceBundle` Pydantic contract for downstream LangGraph nodes."""
    raw = collect_order_evidence(db, order_id=order_id, dispute_id=dispute_id)
    telemetry = raw["telemetry"]
    auth = raw["authentication"]
    fulfillment = raw["fulfillment"]

    return EvidenceBundle(
        order_id=raw["order_id"],
        order_details={
            **raw["transaction"],
            "customer": raw["customer"],
            "evidence_sources": raw["evidence_sources"],
        },
        checkout_ip=telemetry["checkout_ip"],
        checkout_geo=telemetry["checkout_location"],
        device_fingerprint=telemetry["device_fingerprint"],
        otp_verified=auth["otp_verified"],
        three_ds_status=auth["three_ds_status"],
        avs_result=auth["avs_result"],
        cvv_match=auth["cvv_match"],
        shipping_status=fulfillment["delivery_status"],
        delivery_status=fulfillment["delivery_status"],
        purchased_at=raw["transaction"]["purchased_at"],
        delivered_at=fulfillment["delivered_at"],
        delivery_proof=fulfillment["delivery_proof"],
        post_purchase_usage_logs=raw["post_purchase_logs"],
        historical_ips=telemetry["historical_ips"],
        historical_devices=telemetry["historical_devices"],
        historical_session_baselines={
            "ip_matches_history": telemetry["ip_matches_history"],
            "device_matches_history": telemetry["device_matches_history"],
            "billing_shipping_match": auth["billing_shipping_match"],
            "user_agent": telemetry["user_agent"],
            "evidence_sources": raw["evidence_sources"],
        },
    )
