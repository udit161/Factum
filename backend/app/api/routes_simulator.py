"""Built-in Mock Gateway & Dispute Simulator routes for instant demos."""

from __future__ import annotations

import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.db.models import DisputeCase, OrderRecord
from app.db.session import get_db
from app.schemas.dispute import DisputeRead
from app.security.webhook_auth import compute_webhook_signature, verify_webhook_signature
from app.services.evidence_collector import classify_reason_category
from app.services.seed_demo import seed_demo_data

router = APIRouter(prefix="/simulator", tags=["Simulator"])


class SimulateDisputeRequest(BaseModel):
    order_id: str
    dispute_id: str | None = None
    reason_code: str = Field(default="10.4_UNAUTHORIZED")
    buyer_claim: str = Field(
        default="Cardholder claims transaction was unauthorized and not performed by them."
    )
    claimed_amount: float | None = None
    currency: str = "USD"
    gateway_provider: str = "mock"


@router.post("/seed")
def trigger_demo_seed(db: Session = Depends(get_db)):
    """Seed realistic gateways, orders, and pre-analyzed disputes."""
    summary = seed_demo_data(db, run_pipeline=True)
    return {"status": "ok", **summary}


@router.post("/dispute", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
def simulate_chargeback_webhook(payload: SimulateDisputeRequest, db: Session = Depends(get_db)):
    """Simulate a signed payment-gateway chargeback webhook and run the LangGraph pipeline."""
    order = db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{payload.order_id}' not found",
        )

    dispute_id = payload.dispute_id or f"DSP-SIM-{uuid.uuid4().hex[:6].upper()}"
    if db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first():
        dispute_id = f"DSP-SIM-{uuid.uuid4().hex[:6].upper()}"

    amount = payload.claimed_amount if payload.claimed_amount is not None else order.amount
    webhook_body = json.dumps(
        {
            "dispute_id": dispute_id,
            "order_id": payload.order_id,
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
        order_id=payload.order_id,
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
    )
