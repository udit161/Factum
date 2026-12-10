"""Dispute webhook ingestion, arbitration execution, and representment packet export routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.config import get_settings
from app.db.models import DisputeCase, OrderRecord, RepresentmentPacketRecord
from app.db.session import SessionLocal, get_db
from app.messaging.producer import get_kafka_producer
from app.schemas.dispute import DisputeRead, WebhookDisputePayload
from app.schemas.events import DisputeEventEnvelope
from app.security.webhook_auth import require_webhook_signature
from app.services.arbitration_runner import execute_dispute_arbitration
from app.services.evidence_collector import classify_reason_category
from app.services.packet_generator import build_packet_manifest, generate_representment_pdf, save_representment_packet

router = APIRouter(tags=["Disputes"])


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


@router.get("/disputes", response_model=List[DisputeRead])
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


@router.get("/disputes/{dispute_id}", response_model=DisputeRead)
def get_dispute(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    return _serialize_dispute(dispute)


@router.post("/webhooks/disputes", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def ingest_dispute_webhook_v2(
    raw_body: bytes = Depends(require_webhook_signature),
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
    db: Session = Depends(get_db),
):
    """HMAC-verified, idempotent dispute webhook endpoint."""
    payload = WebhookDisputePayload.model_validate_json(raw_body)
    idem_key = x_idempotency_key or f"idem_{payload.dispute_id}"

    existing = (
        db.query(DisputeCase)
        .filter((DisputeCase.idempotency_key == idem_key) | (DisputeCase.dispute_id == payload.dispute_id))
        .first()
    )
    if existing is not None:
        return _serialize_dispute(existing)

    order = db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{payload.order_id}' not found",
        )

    dispute = DisputeCase(
        dispute_id=payload.dispute_id,
        idempotency_key=idem_key,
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

    settings = get_settings()
    if settings.KAFKA_ENABLED:
        producer = get_kafka_producer()
        event = DisputeEventEnvelope(
            event_type="disputes.opened",
            order_id=payload.order_id,
            dispute_id=payload.dispute_id,
            partition_key=payload.order_id,
            payload={
                "dispute_id": payload.dispute_id,
                "idempotency_key": idem_key,
                "order_id": payload.order_id,
                "gateway_name": payload.gateway_provider,
                "reason_code": payload.reason_code,
                "claimed_amount": payload.claimed_amount,
                "currency": payload.currency,
                "buyer_claim_notes": payload.buyer_claim,
            },
        )
        pub = await producer.publish_event(settings.KAFKA_TOPIC_DISPUTES_OPENED, event)
        if pub.get("published"):
            dispute.status = "queued_kafka"
            db.commit()
            db.refresh(dispute)
            return _serialize_dispute(dispute)

    dispute = execute_dispute_arbitration(payload.dispute_id, db)
    return _serialize_dispute(dispute)


@router.post("/disputes/webhook", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def ingest_dispute_webhook(
    background_tasks: BackgroundTasks,
    raw_body: bytes = Depends(require_webhook_signature),
    db: Session = Depends(get_db),
):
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
        idempotency_key=f"idem_{payload.dispute_id}",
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


@router.post("/disputes/{dispute_id}/arbitrate", response_model=DisputeRead)
@router.post("/disputes/{dispute_id}/re-run", response_model=DisputeRead)
def rerun_arbitration(dispute_id: str, db: Session = Depends(get_db)):
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    dispute = execute_dispute_arbitration(dispute_id, db)
    return _serialize_dispute(dispute)


@router.get("/disputes/{dispute_id}/trace")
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


@router.get("/disputes/{dispute_id}/packet")
def download_packet(
    dispute_id: str,
    format: str = Query(default="pdf", pattern="^(pdf|json)$"),
    db: Session = Depends(get_db),
):
    """Stream PDF download via FileResponse or return JSON manifest."""
    dispute = db.query(DisputeCase).filter(DisputeCase.dispute_id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    if format == "json":
        manifest = dispute.packet_manifest or build_packet_manifest(dispute)
        return JSONResponse(
            content=manifest,
            headers={"Content-Disposition": f'attachment; filename="representment_{dispute_id}.json"'},
        )

    pkt = (
        db.query(RepresentmentPacketRecord)
        .filter(RepresentmentPacketRecord.dispute_id == dispute_id)
        .first()
    )
    if pkt is None or not pkt.pdf_path:
        pkt = save_representment_packet(dispute, db)

    return FileResponse(
        path=pkt.pdf_path,
        media_type="application/pdf",
        filename=f"representment_{dispute_id}.pdf",
    )


@router.get("/disputes/{dispute_id}/packet/json")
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


@router.get("/disputes/{dispute_id}/packet/pdf")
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
