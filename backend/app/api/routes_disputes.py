"""Dispute webhook ingestion, arbitration execution, and representment packet export routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.db.models import DisputeCase, OrderRecord
from app.db.session import SessionLocal, get_db
from app.schemas.dispute import DisputeRead, WebhookDisputePayload
from app.security.webhook_auth import verify_webhook_signature
from app.services.evidence_collector import classify_reason_category
from app.services.packet_generator import build_packet_manifest, generate_representment_pdf

router = APIRouter(prefix="/disputes", tags=["Disputes"])


def _run_pipeline_bg(dispute_id: str) -> None:
    db = SessionLocal()
    try:
        run_arbitration_pipeline(db, dispute_id)
    finally:
        db.close()


def _serialize_dispute(d: DisputeCase) -> DisputeRead:
    return DisputeRead(
        dispute_id=d.dispute_id,
        order_id=d.order_id,
        gateway_provider=d.gateway_provider,
        reason_code=d.reason_code,
        reason_category=d.reason_category,
        buyer_claim=d.buyer_claim,
        claimed_amount=d.claimed_amount,
        currency=d.currency,
        status=d.status,
        contradiction_score=d.contradiction_score,
        risk_level=d.risk_level,
        recommended_action=d.recommended_action,
        proof_flags=d.proof_flags or [],
        collected_evidence=d.collected_evidence or {},
        rebuttal_narrative=d.rebuttal_narrative or "",
        rebuttal_source=d.rebuttal_source or "pending",
        agent_trace=d.agent_trace or [],
        packet_manifest=d.packet_manifest or {},
        disputed_at=d.disputed_at,
        updated_at=d.updated_at,
        customer_name=d.order.customer_name if d.order else None,
        product_name=d.order.product_name if d.order else None,
    )


@router.get("", response_model=List[DisputeRead])
def list_disputes(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    reason_category: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(DisputeCase)
    if status_filter:
        query = query.filter(DisputeCase.status == status_filter)
    if reason_category:
        query = query.filter(DisputeCase.reason_category == reason_category)
    if risk_level:
        query = query.filter(DisputeCase.risk_level == risk_level)
    disputes = query.order_by(DisputeCase.disputed_at.desc()).all()
    return [_serialize_dispute(d) for d in disputes]


@router.get("/{dispute_id}", response_model=DisputeRead)
def get_dispute(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    return _serialize_dispute(dispute)


@router.post("/webhook", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def ingest_dispute_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_arbitrate_signature: Optional[str] = Header(default=None, alias="X-Arbitrate-Signature"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    verify_webhook_signature(raw_body, x_arbitrate_signature)

    payload = WebhookDisputePayload.model_validate_json(raw_body)
    order = db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{payload.order_id}' not found",
        )
    if db.query(DisputeCase).filter(DisputeCase.dispute_id == payload.dispute_id).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Dispute '{payload.dispute_id}' already exists",
        )

    dispute = DisputeCase(
        dispute_id=payload.dispute_id,
        order_id=payload.order_id,
        gateway_provider=payload.gateway_provider,
        reason_code=payload.reason_code,
        reason_category=classify_reason_category(payload.reason_code, payload.buyer_claim),
        buyer_claim=payload.buyer_claim,
        claimed_amount=payload.claimed_amount,
        currency=payload.currency,
        status="ingested",
    )
    db.add(dispute)
    db.commit()
    db.refresh(dispute)

    if payload.run_async:
        background_tasks.add_task(_run_pipeline_bg, dispute.dispute_id)
    else:
        run_arbitration_pipeline(db, dispute.dispute_id)
        db.refresh(dispute)

    return _serialize_dispute(dispute)


@router.post("/{dispute_id}/arbitrate", response_model=DisputeRead)
def rerun_arbitration(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    run_arbitration_pipeline(db, dispute_id)
    db.refresh(dispute)
    return _serialize_dispute(dispute)


@router.get("/{dispute_id}/trace")
def inspect_arbitration_trace(dispute_id: str, db: Session = Depends(get_db)):
    """Inspect full LangGraph step_traces, contradiction_report, rebuttal_draft, and packet_manifest."""
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    manifest = dispute.packet_manifest or build_packet_manifest(dispute)
    return {
        "dispute_id": dispute.dispute_id,
        "order_id": dispute.order_id,
        "status": dispute.status,
        "step_traces": dispute.agent_trace or [],
        "contradiction_report": {
            "contradiction_score": manifest.get("contradiction_score_normalized", round(dispute.contradiction_score / 100.0, 4)),
            "verdict_leaning": manifest.get("verdict_leaning", dispute.risk_level),
            "fact_checks": dispute.proof_flags or [],
            "missing_signals": manifest.get("missing_evidence", []),
        },
        "rebuttal_draft": {
            "executive_summary": manifest.get("executive_summary", ""),
            "rebuttal_narrative": dispute.rebuttal_narrative,
            "rebuttal_source": dispute.rebuttal_source,
            "missing_evidence": manifest.get("missing_evidence", []),
            "grounding_verified": manifest.get("grounding_verified", True),
        },
        "packet_manifest": manifest,
    }


@router.get("/{dispute_id}/packet/json")
def download_packet_json(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    manifest = dispute.packet_manifest or build_packet_manifest(dispute)
    return JSONResponse(
        content=manifest,
        headers={
            "Content-Disposition": f'attachment; filename="representment_{dispute_id}.json"'
        },
    )


@router.get("/{dispute_id}/packet/pdf")
def download_packet_pdf(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    manifest = dispute.packet_manifest or build_packet_manifest(dispute)
    pdf_bytes = generate_representment_pdf(manifest)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="representment_{dispute_id}.pdf"'
        },
    )
