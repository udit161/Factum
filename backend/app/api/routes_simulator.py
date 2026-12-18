"""Built-in Mock Gateway & Dispute Simulator routes for instant demos."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.config import get_settings
from app.db.models import DisputeCase, GatewayConnector, MerchantUser, OrderRecord
from app.db.session import get_db
from app.messaging.producer import get_kafka_producer
from app.schemas.dispute import DisputeRead
from app.schemas.events import DisputeEventEnvelope
from app.security.auth import get_current_merchant
from app.security.crypto import EnvelopeCryptoService
from app.security.webhook_auth import compute_webhook_signature, verify_webhook_signature
from app.services.evidence_collector import classify_reason_category
from app.services.redis_service import enforce_rate_limit
from app.services.seed_demo import seed_demo_data

router = APIRouter(prefix="/simulator", tags=["Simulator"])


class SimulateDisputeRequest(BaseModel):
    order_id: str | None = None
    dispute_id: str | None = None
    reason_code: str = Field(default="10.4_UNAUTHORIZED")
    buyer_claim: str = Field(
        default="Cardholder claims transaction was unauthorized and not performed by them."
    )
    claimed_amount: float | None = None
    currency: str = "USD"
    gateway_provider: str = "mock"
    auto_seed_order: bool = True


def _ensure_mock_gateway(db: Session, merchant_id: str = "merch_default") -> str:
    gw_id = "gw_mock_sim" if merchant_id == "merch_default" else f"gw_mock_{merchant_id[:12]}"
    gw = db.query(GatewayConnector).filter(GatewayConnector.id == gw_id).first()
    if gw is None:
        crypto = EnvelopeCryptoService()
        creds = {"merchant_id": merchant_id, "api_secret": "mock_sec_auto"}
        gw = GatewayConnector(
            id=gw_id,
            merchant_id=merchant_id,
            name="Factum Mock Gateway",
            provider="mock",
            environment="sandbox",
            status="connected",
            encrypted_credentials=crypto.encrypt_credentials(creds),
            masked_preview=crypto.mask_credentials(creds),
        )
        db.add(gw)
        db.commit()
    return gw.id


def _create_simulated_order(
    db: Session,
    order_id: str,
    reason_code: str,
    amount: float,
    currency: str,
    merchant_id: str = "merch_default",
) -> OrderRecord:
    now = datetime.now(timezone.utc)
    gw_id = _ensure_mock_gateway(db, merchant_id=merchant_id)
    is_inr = "13.1" in reason_code or "not_received" in reason_code.lower()
    order = OrderRecord(
        order_id=order_id,
        merchant_id=merchant_id,
        gateway_id=gw_id,
        customer_id=f"CUST-{uuid.uuid4().hex[:5].upper()}",
        customer_name="Alex Rivera" if not is_inr else "Jordan Blake",
        customer_email="alex.rivera@example.com" if not is_inr else "jordan.blake@example.com",
        amount=amount,
        currency=currency,
        product_name="Studio Pro Bundle + Cloud License",
        product_type="physical_and_digital",
        checkout_ip="73.162.44.19",
        checkout_location="Austin, TX, US",
        device_fingerprint="fp_macbook_sim_01",
        historical_ips=["73.162.44.19"],
        historical_devices=["fp_macbook_sim_01"],
        otp_verified=True,
        three_ds_status="3ds2_verified",
        avs_result="full_match",
        cvv_match=True,
        shipping_address="500 Congress Ave, Austin, TX 78701",
        courier_name="UPS Express",
        tracking_number=f"1ZSIM{uuid.uuid4().hex[:10].upper()}",
        delivery_status="delivered",
        delivered_at=now - timedelta(days=2),
        delivery_proof={
            "signed_by": "A. RIVERA" if not is_inr else "J. BLAKE",
            "gps_coords": "30.2672,-97.7431",
        },
        post_purchase_logs=[
            {
                "timestamp": (now - timedelta(days=1, hours=6)).isoformat(),
                "event_type": "app_session",
                "detail": "Active post-purchase session from home IP and trusted device",
                "ip": "73.162.44.19",
                "device_fingerprint": "fp_macbook_sim_01",
            }
        ],
        purchased_at=now - timedelta(days=4),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.post("/seed")
def trigger_demo_seed(
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Seed realistic gateways, orders, and pre-analyzed disputes."""
    summary = seed_demo_data(db, run_pipeline=True)
    return {"status": "ok", "merchant_id": current_user.merchant_id, **summary}


@router.post("/dispute", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
@router.post("/chargeback", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def simulate_chargeback_webhook(
    request: Request,
    payload: SimulateDisputeRequest,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Simulate a signed payment-gateway chargeback webhook, emit `disputes.opened` when Kafka is enabled, or run directly."""
    settings = get_settings()
    enforce_rate_limit(request, "simulator", limit=settings.SIMULATOR_RATE_LIMIT_PER_MIN)
    order_id = payload.order_id or f"ORD-SIM-{uuid.uuid4().hex[:6].upper()}"
    order = (
        db.query(OrderRecord)
        .filter(OrderRecord.order_id == order_id, OrderRecord.merchant_id == current_user.merchant_id)
        .first()
    )
    if order is None:
        if payload.auto_seed_order:
            if db.query(OrderRecord).filter(OrderRecord.order_id == order_id).first():
                order_id = f"ORD-SIM-{uuid.uuid4().hex[:6].upper()}"
            order = _create_simulated_order(
                db,
                order_id=order_id,
                reason_code=payload.reason_code,
                amount=payload.claimed_amount or 499.0,
                currency=payload.currency,
                merchant_id=current_user.merchant_id,
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Order '{order_id}' not found",
            )

    dispute_id = payload.dispute_id or f"DSP-SIM-{uuid.uuid4().hex[:6].upper()}"
    if db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first():
        dispute_id = f"DSP-SIM-{uuid.uuid4().hex[:6].upper()}"

    amount = payload.claimed_amount if payload.claimed_amount is not None else order.amount
    webhook_body = json.dumps(
        {
            "dispute_id": dispute_id,
            "order_id": order.order_id,
            "gateway_provider": payload.gateway_provider,
            "reason_code": payload.reason_code,
            "buyer_claim": payload.buyer_claim,
            "claimed_amount": amount,
            "currency": payload.currency,
        }
    ).encode("utf-8")

    ts = str(int(time.time()))
    sig = compute_webhook_signature(webhook_body, ts)
    verify_webhook_signature(webhook_body, f"t={ts},v1={sig}")

    dispute = DisputeCase(
        dispute_id=dispute_id,
        merchant_id=current_user.merchant_id,
        order_id=order.order_id,
        gateway_provider=payload.gateway_provider,
        reason_code=payload.reason_code,
        reason_category=classify_reason_category(payload.reason_code, payload.buyer_claim),
        buyer_claim=payload.buyer_claim,
        claimed_amount=amount,
        currency=payload.currency,
        status="ingested",
    )
    db.add(dispute)
    db.commit()

    settings = get_settings()
    producer = get_kafka_producer()
    event = DisputeEventEnvelope(
        event_type="disputes.opened",
        order_id=order.order_id,
        dispute_id=dispute_id,
        partition_key=order.order_id,
        payload={
            "dispute_id": dispute_id,
            "order_id": order.order_id,
            "gateway_name": payload.gateway_provider,
            "reason_code": payload.reason_code,
            "claimed_amount": amount,
            "currency": payload.currency,
            "buyer_claim_notes": payload.buyer_claim,
        },
    )

    event_status = "direct_execution"
    if settings.KAFKA_ENABLED:
        pub_result = await producer.publish_event(settings.KAFKA_TOPIC_DISPUTES_OPENED, event)
        if pub_result.get("published"):
            dispute.status = "queued_kafka"
            db.commit()
            event_status = "published_to_kafka"
        else:
            run_arbitration_pipeline(db, dispute_id)
            event_status = f"direct_fallback:{pub_result.get('status')}"
    else:
        run_arbitration_pipeline(db, dispute_id)

    db.refresh(dispute)

    return DisputeRead(
        dispute_id=dispute.dispute_id,
        order_id=dispute.order_id,
        gateway_provider=dispute.gateway_provider,
        reason_code=dispute.reason_code,
        reason_category=dispute.reason_category,
        buyer_claim=dispute.buyer_claim,
        claimed_amount=dispute.claimed_amount,
        currency=dispute.currency,
        status=dispute.status,
        contradiction_score=dispute.contradiction_score,
        risk_level=dispute.risk_level,
        recommended_action=dispute.recommended_action,
        proof_flags=dispute.proof_flags or [],
        collected_evidence=dispute.collected_evidence or {},
        rebuttal_narrative=dispute.rebuttal_narrative or "",
        rebuttal_source=dispute.rebuttal_source or "pending",
        agent_trace=dispute.agent_trace or [],
        packet_manifest=dispute.packet_manifest or {},
        disputed_at=dispute.disputed_at,
        updated_at=dispute.updated_at,
        customer_name=order.customer_name,
        product_name=order.product_name,
        event_id=event.event_id,
        event_status=event_status,
    )
