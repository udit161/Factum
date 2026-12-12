"""Representment Packet Generator: builds structured JSON manifest and bank-ready PDF."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import DisputeCase, RepresentmentPacketRecord
from app.schemas.dispute import ContradictionReport
from app.schemas.packet import RebuttalDraft

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_AVAILABLE = True
except ImportError:  # pragma: no cover
    REPORTLAB_AVAILABLE = False


def build_packet_manifest(
    dispute: DisputeCase,
    report: Optional[ContradictionReport] = None,
    draft: Optional[RebuttalDraft] = None,
) -> Dict[str, Any]:
    """Build structured JSON evidence manifest for bank/gateway representment."""
    evidence = dispute.collected_evidence or {}
    missing_evidence = (
        list(draft.missing_evidence)
        if draft and draft.missing_evidence
        else (list(report.missing_signals) if report else [])
    )
    verdict_leaning = (
        report.verdict_leaning
        if report
        else (
            "strong_rebuttal"
            if dispute.contradiction_score >= 70
            else ("moderate_rebuttal" if dispute.contradiction_score >= 40 else "weak_defense")
        )
    )

    return {
        "packet_id": f"PKT-{dispute.dispute_id}",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dispute_id": dispute.dispute_id,
        "order_id": dispute.order_id,
        "merchant_recommendation": dispute.recommended_action,
        "contradiction_score": dispute.contradiction_score,
        "contradiction_score_normalized": round(dispute.contradiction_score / 100.0, 4),
        "verdict_leaning": verdict_leaning,
        "risk_level": dispute.risk_level,
        "dispute_summary": {
            "gateway_provider": dispute.gateway_provider,
            "reason_code": dispute.reason_code,
            "reason_category": dispute.reason_category,
            "buyer_claim": dispute.buyer_claim,
            "claimed_amount": dispute.claimed_amount,
            "currency": dispute.currency,
            "disputed_at": dispute.disputed_at.isoformat(),
        },
        "timeline": evidence.get("timeline", []),
        "proof_flags": dispute.proof_flags or [],
        "missing_evidence": missing_evidence,
        "supporting_evidence": {
            "customer": evidence.get("customer", {}),
            "transaction": evidence.get("transaction", {}),
            "telemetry": evidence.get("telemetry", {}),
            "authentication": evidence.get("authentication", {}),
            "fulfillment": evidence.get("fulfillment", {}),
            "post_purchase_logs": evidence.get("post_purchase_logs", []),
            "evidence_sources": evidence.get("evidence_sources", {}),
            "uploaded_evidence": dispute.uploaded_evidence or [],
        },
        "uploaded_evidence": dispute.uploaded_evidence or [],
        "executive_summary": draft.executive_summary if draft else "",
        "rebuttal_narrative": dispute.rebuttal_narrative,
        "rebuttal_source": dispute.rebuttal_source,
        "grounding_verified": draft.grounding_verified if draft else True,
    }


def _minimal_pdf_fallback(manifest: Dict[str, Any]) -> bytes:
    """Pure-Python minimal PDF 1.4 fallback when ReportLab/WeasyPrint is unavailable."""
    summary = manifest.get("dispute_summary", {})
    lines = [
        f"FACTUM - REPRESENTMENT PACKET {manifest.get('packet_id')}",
        f"Dispute: {manifest.get('dispute_id')} | Order: {manifest.get('order_id')}",
        f"Gateway: {summary.get('gateway_provider')} | Reason: {summary.get('reason_code')}",
        f"Amount: {summary.get('currency')} {summary.get('claimed_amount', 0):.2f}",
        f"Score: {manifest.get('contradiction_score')}/100 | Verdict: {manifest.get('verdict_leaning')}",
        f"Recommendation: {manifest.get('merchant_recommendation')}",
        f"Missing Evidence: {', '.join(manifest.get('missing_evidence') or ['None'])}",
    ]
    text_ops = ["BT", "/F1 11 Tf", "50 740 Td", "15 TL"]
    for idx, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            text_ops.append(f"({safe}) Tj")
        else:
            text_ops.append(f"T* ({safe}) Tj")
    text_ops.append("ET")
    stream_bytes = "\n".join(text_ops).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii") + stream_bytes + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def generate_representment_pdf(manifest: Dict[str, Any]) -> bytes:
    """Render a clean, bank-ready Representment Evidence Packet PDF using ReportLab (with pure-Python fallback)."""
    if not REPORTLAB_AVAILABLE:  # pragma: no cover
        return _minimal_pdf_fallback(manifest)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Representment Packet - {manifest['dispute_id']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ArbitrateTitle",
        parent=styles["Heading1"],
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "ArbitrateH2",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "ArbitrateBody",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )

    summary = manifest.get("dispute_summary", {})
    evidence = manifest.get("supporting_evidence", {})
    customer = evidence.get("customer", {})
    telemetry = evidence.get("telemetry", {})
    auth = evidence.get("authentication", {})
    fulfillment = evidence.get("fulfillment", {})

    story: List[Any] = []
    story.append(Paragraph("FACTUM — CHARGEBACK REPRESENTMENT PACKET", title_style))
    story.append(
        Paragraph(
            f"Packet ID: <b>{escape(str(manifest['packet_id']))}</b> | Generated: {escape(str(manifest['generated_at']))} | "
            f"Recommendation: <b>{escape(str(manifest['merchant_recommendation']))}</b>",
            body_style,
        )
    )
    story.append(Spacer(1, 10))

    # Summary Table
    overview_data = [
        ["Dispute ID", manifest["dispute_id"], "Order ID", manifest["order_id"]],
        ["Gateway", str(summary.get("gateway_provider", "mock")).upper(), "Reason Code", summary.get("reason_code", "")],
        ["Customer", customer.get("name", "N/A"), "Disputed Amount", f"{summary.get('currency', 'USD')} {summary.get('claimed_amount', 0):.2f}"],
        ["Contradiction Score", f"{manifest['contradiction_score']} / 100", "Verdict Leaning", str(manifest.get("verdict_leaning", manifest.get("risk_level", "")))],
    ]
    overview_table = Table(overview_data, colWidths=[1.4 * inch, 2.1 * inch, 1.4 * inch, 2.2 * inch])
    overview_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(overview_table)

    # Buyer Claim vs Rebuttal
    story.append(Paragraph("1. Cardholder Claim", h2_style))
    story.append(Paragraph(escape(str(summary.get("buyer_claim", "No claim text provided."))), body_style))

    story.append(Paragraph("2. Merchant Rebuttal Statement", h2_style))
    for para in (manifest.get("rebuttal_narrative") or "").split("\n"):
        if para.strip():
            story.append(Paragraph(escape(para.strip()), body_style))
            story.append(Spacer(1, 4))

    # Contradiction Flags
    story.append(Paragraph("3. Deterministic Contradiction Findings", h2_style))
    flag_rows = [["Rule ID", "Category", "Contradicts?", "Summary"]]
    for flag in manifest.get("proof_flags", []):
        flag_rows.append(
            [
                flag.get("rule_id", ""),
                flag.get("category", ""),
                "YES" if flag.get("contradicts_claim") else "NO",
                Paragraph(escape(str(flag.get("summary", ""))), body_style),
            ]
        )
    flag_table = Table(flag_rows, colWidths=[1.65 * inch, 1.15 * inch, 0.85 * inch, 3.45 * inch])
    flag_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(flag_table)

    # Supporting Telemetry & Fulfillment
    story.append(Paragraph("4. Technical Telemetry, Authentication & Fulfillment Proofs", h2_style))
    tech_rows = [
        ["Checkout IP & Location", f"{telemetry.get('checkout_ip', 'N/A')} ({telemetry.get('checkout_location', 'N/A')})"],
        ["Device Fingerprint", f"{telemetry.get('device_fingerprint', 'N/A')} (Historical match: {telemetry.get('device_matches_history')})"],
        ["Authentication (3DS/OTP/AVS)", f"OTP={auth.get('otp_verified')}, 3DS={auth.get('three_ds_status')}, AVS={auth.get('avs_result')}, CVV={auth.get('cvv_match')}"],
        ["Courier & Tracking", f"{fulfillment.get('courier_name', 'N/A')} | {fulfillment.get('tracking_number', 'N/A')} | Status: {fulfillment.get('delivery_status', 'N/A')}"],
        ["Delivery Timestamp & POD", f"{fulfillment.get('delivered_at', 'N/A')} | Proof: {fulfillment.get('delivery_proof', {})}"],
    ]
    tech_table = Table(tech_rows, colWidths=[2.0 * inch, 5.1 * inch])
    tech_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tech_table)

    # Chronological Timeline
    story.append(Paragraph("5. Chronological Event Timeline", h2_style))
    timeline_rows = [["Timestamp (UTC)", "Event", "Detail"]]
    for event in manifest.get("timeline", []):
        timeline_rows.append(
            [
                event.get("timestamp", "")[:19].replace("T", " "),
                event.get("event", ""),
                Paragraph(escape(str(event.get("detail", ""))), body_style),
            ]
        )
    timeline_table = Table(timeline_rows, colWidths=[1.4 * inch, 1.7 * inch, 4.0 * inch])
    timeline_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(timeline_table)

    # Missing-Evidence Checklist
    story.append(Paragraph("6. Missing-Evidence Checklist", h2_style))
    missing = manifest.get("missing_evidence") or []
    if missing:
        for item in missing:
            story.append(Paragraph(f"• {escape(str(item))}", body_style))
    else:
        story.append(Paragraph("• None — all primary telemetry, auth, fulfillment, and usage signals present.", body_style))

    # Uploaded Merchant Evidence Artifacts
    uploaded = manifest.get("uploaded_evidence") or []
    if uploaded:
        story.append(Paragraph("7. Merchant Uploaded Evidence Artifacts", h2_style))
        upload_rows = [["Type", "Filename", "SHA-256 (prefix)", "Description"]]
        for art in uploaded:
            upload_rows.append(
                [
                    str(art.get("evidence_type", "other")),
                    Paragraph(escape(str(art.get("filename", ""))), body_style),
                    str(art.get("sha256", ""))[:16],
                    Paragraph(escape(str(art.get("description", ""))), body_style),
                ]
            )
        upload_table = Table(upload_rows, colWidths=[1.1 * inch, 2.0 * inch, 1.3 * inch, 2.7 * inch])
        upload_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(upload_table)
        for art in uploaded:
            file_path = art.get("storage_path")
            ctype = str(art.get("content_type", "")).lower()
            if file_path and Path(file_path).exists() and ctype.startswith("image/"):
                try:
                    story.append(Spacer(1, 6))
                    story.append(Paragraph(f"Exhibit: {escape(str(art.get('filename', 'image')))}", body_style))
                    story.append(RLImage(str(file_path), width=4.5 * inch, height=2.5 * inch, kind="proportional"))
                except Exception:
                    pass

    doc.build(story)
    return buffer.getvalue()


def save_representment_packet(
    dispute: DisputeCase,
    db: Session,
    report: Optional[ContradictionReport] = None,
    draft: Optional[RebuttalDraft] = None,
) -> RepresentmentPacketRecord:
    """Generate bank-ready PDF + JSON manifest and persist to RepresentmentPacketRecord."""
    settings = get_settings()
    storage_dir = Path(settings.PACKET_STORAGE_DIR)
    storage_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_packet_manifest(dispute, report=report, draft=draft)
    pdf_bytes = generate_representment_pdf(manifest)

    pdf_file = storage_dir / f"representment_{dispute.dispute_id}.pdf"
    pdf_file.write_bytes(pdf_bytes)

    dispute.packet_manifest = manifest
    packet_id = manifest["packet_id"]

    record = (
        db.query(RepresentmentPacketRecord)
        .filter(RepresentmentPacketRecord.packet_id == packet_id)
        .first()
    )
    if record is None:
        record = RepresentmentPacketRecord(
            packet_id=packet_id,
            dispute_id=dispute.dispute_id,
            pdf_path=str(pdf_file),
            manifest_json=manifest,
        )
        db.add(record)
    else:
        record.pdf_path = str(pdf_file)
        record.manifest_json = manifest
        record.generated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)
    return record
