"""Dispute webhook ingestion, arbitration execution, and representment packet export routes."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default as email_default_policy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.config import get_settings
from app.db.models import (
    DisputeCase,
    GatewayConnector,
    MerchantUser,
    OrderRecord,
    RepresentmentPacketRecord,
    RuleCalibrationLog,
)
from app.db.session import SessionLocal, get_db
from app.messaging.producer import get_kafka_producer
from app.schemas.dispute import DisputeRead, OutcomeUpdateRequest, SubmitRepresentmentRequest, WebhookDisputePayload
from app.schemas.events import DisputeEventEnvelope
from app.security.auth import get_current_merchant
from app.security.webhook_auth import require_webhook_signature
from app.services.arbitration_runner import execute_dispute_arbitration
from app.services.evidence_collector import classify_reason_category
from app.services.gateway_adapters import get_gateway_adapter
from app.services.packet_generator import build_packet_manifest, generate_representment_pdf, save_representment_packet
from app.services.redis_service import (
    dequeue_arbitration_job,
    enforce_rate_limit,
    enqueue_arbitration_job,
    get_cached_idempotency,
    set_cached_idempotency,
)

router = APIRouter(tags=["Disputes"])


def _run_pipeline_bg(dispute_id: str) -> None:
    queued_id = dequeue_arbitration_job() or dispute_id
    db = SessionLocal()
    try:
        run_arbitration_pipeline(db, queued_id)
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
        uploaded_evidence=d.uploaded_evidence or [],
        submitted_at=d.submitted_at,
        outcome_status=d.outcome_status,
        outcome_notes=d.outcome_notes or "",
        outcome_recorded_at=d.outcome_recorded_at,
        disputed_at=d.disputed_at,
        updated_at=d.updated_at,
        customer_name=d.order.customer_name if d.order else None,
        product_name=d.order.product_name if d.order else None,
    )


@router.get("/disputes", response_model=List[DisputeRead])
def list_disputes(
    request: Request,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    reason_category: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    enforce_rate_limit(request, f"disputes_list:{current_user.merchant_id}", limit=120, window_seconds=60)
    query = db.query(DisputeCase).filter(DisputeCase.merchant_id == current_user.merchant_id)
    if status_filter:
        query = query.filter(DisputeCase.status == status_filter)
    if reason_category:
        query = query.filter(DisputeCase.reason_category == reason_category)
    if risk_level:
        query = query.filter(DisputeCase.risk_level == risk_level)
    disputes = query.order_by(DisputeCase.disputed_at.desc()).offset(offset).limit(limit).all()
    return [_serialize_dispute(d) for d in disputes]


@router.get("/disputes/{dispute_id}", response_model=DisputeRead)
def get_dispute(
    dispute_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    return _serialize_dispute(dispute)


@router.post("/webhooks/disputes", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def ingest_dispute_webhook_v2(
    request: Request,
    background_tasks: BackgroundTasks,
    raw_body: bytes = Depends(require_webhook_signature),
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
    db: Session = Depends(get_db),
):
    """HMAC-verified, idempotent dispute webhook endpoint with Redis rate-limiting and caching."""
    settings = get_settings()
    enforce_rate_limit(request, "webhooks_disputes", limit=settings.WEBHOOK_RATE_LIMIT_PER_MIN)

    payload = WebhookDisputePayload.model_validate_json(raw_body)
    idem_key = x_idempotency_key or f"idem_{payload.dispute_id}"

    cached_dispute_id = get_cached_idempotency(idem_key)
    if cached_dispute_id:
        cached_existing = db.query(DisputeCase).filter(DisputeCase.dispute_id == cached_dispute_id).first()
        if cached_existing is not None:
            return _serialize_dispute(cached_existing)

    existing = (
        db.query(DisputeCase)
        .filter((DisputeCase.idempotency_key == idem_key) | (DisputeCase.dispute_id == payload.dispute_id))
        .first()
    )
    if existing is not None:
        set_cached_idempotency(idem_key, existing.dispute_id)
        return _serialize_dispute(existing)

    order = db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{payload.order_id}' not found",
        )

    dispute = DisputeCase(
        dispute_id=payload.dispute_id,
        merchant_id=order.merchant_id,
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
    set_cached_idempotency(idem_key, dispute.dispute_id)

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

    if payload.run_async and settings.REDIS_QUEUE_ENABLED:
        if enqueue_arbitration_job(dispute.dispute_id):
            dispute.status = "queued_redis"
            db.commit()
            db.refresh(dispute)
        background_tasks.add_task(_run_pipeline_bg, dispute.dispute_id)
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
        merchant_id=order.merchant_id,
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
def rerun_arbitration(
    dispute_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    dispute = execute_dispute_arbitration(dispute_id, db)
    return _serialize_dispute(dispute)


@router.get("/disputes/{dispute_id}/trace")
def inspect_arbitration_trace(
    dispute_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Inspect full LangGraph step_traces, contradiction_report, rebuttal_draft, and packet_manifest."""
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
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
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Stream PDF download via FileResponse or return JSON manifest."""
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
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
def download_packet_json(
    dispute_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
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
def download_packet_pdf(
    dispute_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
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


@router.post("/webhooks/disputes/{provider}", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def ingest_provider_webhook(
    provider: str,
    request: Request,
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
    db: Session = Depends(get_db),
):
    """Provider-specific webhook endpoint (Stripe, Razorpay, PayPal, Mock) with native signature check."""
    settings = get_settings()
    enforce_rate_limit(request, f"webhooks_{provider}", limit=settings.WEBHOOK_RATE_LIMIT_PER_MIN)

    raw_body = await request.body()
    adapter = get_gateway_adapter(provider)
    if not adapter.verify_webhook_signature(raw_body, request.headers, settings.WEBHOOK_HMAC_SECRET):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid provider webhook signature")

    raw_json = json.loads(raw_body.decode("utf-8"))
    payload = adapter.normalize_webhook(raw_json)
    idem_key = x_idempotency_key or f"idem_{provider}_{payload.dispute_id}"

    existing = (
        db.query(DisputeCase)
        .filter((DisputeCase.idempotency_key == idem_key) | (DisputeCase.dispute_id == payload.dispute_id))
        .first()
    )
    if existing is not None:
        return _serialize_dispute(existing)

    order = db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order '{payload.order_id}' not found")

    dispute = DisputeCase(
        dispute_id=payload.dispute_id,
        merchant_id=order.merchant_id,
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
    set_cached_idempotency(idem_key, dispute.dispute_id)
    dispute = execute_dispute_arbitration(dispute.dispute_id, db)
    return _serialize_dispute(dispute)


MAX_EVIDENCE_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EVIDENCE_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "text/plain",
}


def _validate_evidence_payload(content_type: str, data: bytes) -> None:
    if len(data) > MAX_EVIDENCE_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Evidence file exceeds {MAX_EVIDENCE_UPLOAD_BYTES // (1024 * 1024)} MB limit",
        )
    ctype = content_type.split(";")[0].strip().lower()
    if ctype not in ALLOWED_EVIDENCE_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported evidence content type '{ctype}'. Allowed: PDF, PNG, JPEG, plain text.",
        )
    if ctype == "application/pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid PDF file header")
    if ctype == "image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid PNG file header")
    if ctype == "image/jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JPEG file header")


def _extract_upload_from_request(content_type: str, body: bytes) -> Dict[str, Any]:
    """Parse either multipart/form-data or application/json evidence upload without requiring python-multipart."""
    if len(body) > MAX_EVIDENCE_UPLOAD_BYTES + 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Request payload too large",
        )
    ct_lower = (content_type or "").lower()
    if "application/json" in ct_lower:
        data = json.loads(body.decode("utf-8"))
        raw_bytes = base64.b64decode(data["content_base64"])
        return {
            "filename": data.get("filename", "evidence.bin"),
            "content_type": data.get("content_type", "application/octet-stream"),
            "evidence_type": data.get("evidence_type", "other"),
            "description": data.get("description", ""),
            "data": raw_bytes,
        }

    if "multipart/form-data" in ct_lower:
        mime_msg = BytesParser(policy=email_default_policy).parsebytes(
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
        )
        filename = "evidence.bin"
        file_ctype = "application/octet-stream"
        file_bytes = b""
        evidence_type = "other"
        description = ""
        for part in mime_msg.iter_parts():
            disp_name = part.get_param("name", header="content-disposition")
            part_filename = part.get_filename()
            payload_bytes = part.get_payload(decode=True) or b""
            if part_filename or disp_name == "file":
                filename = part_filename or filename
                file_ctype = part.get_content_type() or file_ctype
                file_bytes = payload_bytes
            elif disp_name == "evidence_type":
                evidence_type = payload_bytes.decode("utf-8", errors="ignore").strip() or evidence_type
            elif disp_name == "description":
                description = payload_bytes.decode("utf-8", errors="ignore").strip()
        if not file_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No file content found in multipart upload")
        return {
            "filename": filename,
            "content_type": file_ctype,
            "evidence_type": evidence_type,
            "description": description,
            "data": file_bytes,
        }

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Upload must be multipart/form-data or application/json",
    )


@router.post("/disputes/{dispute_id}/evidence", response_model=DisputeRead, status_code=status.HTTP_201_CREATED)
async def upload_dispute_evidence(
    dispute_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Upload POD PDFs, support chat transcripts, or screenshots and embed into the representment packet."""
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    raw_body = await request.body()
    parsed = _extract_upload_from_request(request.headers.get("content-type", ""), raw_body)
    _validate_evidence_payload(parsed["content_type"], parsed["data"])
    safe_name = Path(parsed["filename"]).name or f"artifact_{uuid.uuid4().hex[:6]}.bin"

    settings = get_settings()
    upload_dir = (Path(settings.PACKET_STORAGE_DIR) / "uploads" / dispute_id).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = (upload_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}").resolve()
    if not target_path.is_relative_to(upload_dir):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload filename")
    target_path.write_bytes(parsed["data"])

    artifact_entry = {
        "artifact_id": f"EVD-{uuid.uuid4().hex[:8].upper()}",
        "filename": safe_name,
        "content_type": parsed["content_type"],
        "evidence_type": parsed["evidence_type"],
        "description": parsed["description"],
        "size_bytes": len(parsed["data"]),
        "sha256": hashlib.sha256(parsed["data"]).hexdigest(),
        "storage_path": str(target_path),
        "uploaded_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }

    existing_uploads = list(dispute.uploaded_evidence or [])
    existing_uploads.append(artifact_entry)
    dispute.uploaded_evidence = existing_uploads
    db.commit()
    db.refresh(dispute)

    save_representment_packet(dispute, db)
    db.refresh(dispute)
    return _serialize_dispute(dispute)


@router.post("/disputes/{dispute_id}/submit", response_model=DisputeRead)
def submit_representment(
    dispute_id: str,
    payload: SubmitRepresentmentRequest = SubmitRepresentmentRequest(),
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Submit generated representment packet to the payment gateway and mark dispute as submitted."""
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    manifest = dispute.packet_manifest or build_packet_manifest(dispute)
    gw = None
    if payload.gateway_id:
        gw = (
            db.query(GatewayConnector)
            .filter(GatewayConnector.id == payload.gateway_id, GatewayConnector.merchant_id == current_user.merchant_id)
            .first()
        )
    elif dispute.order and dispute.order.gateway_id:
        gw = db.query(GatewayConnector).filter(GatewayConnector.id == dispute.order.gateway_id).first()

    if gw is not None:
        adapter = get_gateway_adapter(gw.provider)
        submission_meta = adapter.submit_representment(gw, dispute.dispute_id, manifest)
        manifest["gateway_submission"] = submission_meta
        dispute.packet_manifest = manifest

    dispute.status = "submitted"
    dispute.submitted_at = datetime.now(timezone.utc)
    if payload.notes:
        dispute.outcome_notes = payload.notes
    db.commit()
    db.refresh(dispute)
    return _serialize_dispute(dispute)


@router.post("/disputes/{dispute_id}/outcome", response_model=DisputeRead)
def record_dispute_outcome(
    dispute_id: str,
    payload: OutcomeUpdateRequest,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Record final bank outcome (WON, LOST, EXPIRED) and log fired contradiction rules for calibration."""
    dispute = (
        db.query(DisputeCase)
        .filter(DisputeCase.dispute_id == dispute_id, DisputeCase.merchant_id == current_user.merchant_id)
        .first()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    dispute.outcome_status = payload.outcome
    dispute.outcome_notes = payload.notes
    dispute.outcome_recorded_at = datetime.now(timezone.utc)
    dispute.status = payload.outcome.lower()

    # Clear prior calibration logs for this dispute if outcome is updated, then record current proof_flags
    db.query(RuleCalibrationLog).filter(RuleCalibrationLog.dispute_id == dispute_id).delete()
    for flag in dispute.proof_flags or []:
        db.add(
            RuleCalibrationLog(
                id=f"cal_{uuid.uuid4().hex[:12]}",
                dispute_id=dispute.dispute_id,
                merchant_id=dispute.merchant_id,
                rule_id=str(flag.get("rule_id", "unknown")),
                rule_weight=int(flag.get("weight", 0)),
                contradicts_claim=bool(flag.get("contradicts_claim", False)),
                outcome=payload.outcome,
            )
        )

    db.commit()
    db.refresh(dispute)
    return _serialize_dispute(dispute)
