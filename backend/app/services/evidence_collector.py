"""Evidence Collection Service: aggregates all telemetry, auth, delivery, and usage records for an order."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.db.models import DisputeCase, OrderRecord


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


def collect_order_evidence(db: Session, order_id: str, dispute: DisputeCase | None = None) -> Dict[str, Any]:
    """Aggregate all structured evidence tied to `order_id`."""
    order = db.query(OrderRecord).filter(OrderRecord.order_id == order_id).first()
    if order is None:
        raise ValueError(f"Order '{order_id}' not found in monitored records")

    ip_match = order.checkout_ip in (order.historical_ips or [])
    device_match = order.device_fingerprint in (order.historical_devices or [])

    timeline: List[Dict[str, Any]] = [
        {
            "timestamp": order.purchased_at.isoformat(),
            "event": "ORDER_PLACED",
            "detail": (
                f"Order {order.order_id} ({order.currency} {order.amount:.2f}) placed from "
                f"IP {order.checkout_ip} ({order.checkout_location}), device {order.device_fingerprint}."
            ),
        },
        {
            "timestamp": order.purchased_at.isoformat(),
            "event": "AUTH_VERIFICATION",
            "detail": (
                f"OTP verified={order.otp_verified}, 3DS={order.three_ds_status}, "
                f"AVS={order.avs_result}, CVV match={order.cvv_match}."
            ),
        },
    ]

    if order.delivered_at:
        timeline.append(
            {
                "timestamp": order.delivered_at.isoformat(),
                "event": "COURIER_DELIVERED",
                "detail": (
                    f"{order.courier_name} tracking {order.tracking_number} marked '{order.delivery_status}' "
                    f"at {order.shipping_address}."
                ),
            }
        )

    for log in order.post_purchase_logs or []:
        timeline.append(
            {
                "timestamp": log.get("timestamp", order.purchased_at.isoformat()),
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
                "timestamp": dispute.disputed_at.isoformat(),
                "event": "CHARGEBACK_DISPUTE_FILED",
                "detail": f"Dispute {dispute.dispute_id} ({dispute.reason_code}): {dispute.buyer_claim}",
            }
        )

    timeline.sort(key=lambda item: item["timestamp"])

    return {
        "order_id": order.order_id,
        "gateway_id": order.gateway_id,
        "customer": {
            "customer_id": order.customer_id,
            "name": order.customer_name,
            "email": order.customer_email,
        },
        "transaction": {
            "amount": order.amount,
            "currency": order.currency,
            "product_name": order.product_name,
            "product_type": order.product_type,
            "purchased_at": order.purchased_at.isoformat(),
        },
        "telemetry": {
            "checkout_ip": order.checkout_ip,
            "checkout_location": order.checkout_location,
            "device_fingerprint": order.device_fingerprint,
            "historical_ips": order.historical_ips or [],
            "historical_devices": order.historical_devices or [],
            "ip_matches_history": ip_match,
            "device_matches_history": device_match,
        },
        "authentication": {
            "otp_verified": order.otp_verified,
            "three_ds_status": order.three_ds_status,
            "avs_result": order.avs_result,
            "cvv_match": order.cvv_match,
        },
        "fulfillment": {
            "shipping_address": order.shipping_address,
            "courier_name": order.courier_name,
            "tracking_number": order.tracking_number,
            "delivery_status": order.delivery_status,
            "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
            "delivery_proof": order.delivery_proof or {},
        },
        "post_purchase_logs": order.post_purchase_logs or [],
        "timeline": timeline,
    }
