"""Representment Packet Generator: builds structured JSON manifest and bank-ready PDF."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.db.models import DisputeCase


def build_packet_manifest(dispute: DisputeCase) -> Dict[str, Any]:
    """Build structured JSON evidence manifest for bank/gateway representment."""
    evidence = dispute.collected_evidence or {}
    return {
        "packet_id": f"PKT-{dispute.dispute_id}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dispute_id": dispute.dispute_id,
        "order_id": dispute.order_id,
        "merchant_recommendation": dispute.recommended_action,
        "contradiction_score": dispute.contradiction_score,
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
        "supporting_evidence": {
            "customer": evidence.get("customer", {}),
            "transaction": evidence.get("transaction", {}),
            "telemetry": evidence.get("telemetry", {}),
            "authentication": evidence.get("authentication", {}),
            "fulfillment": evidence.get("fulfillment", {}),
            "post_purchase_logs": evidence.get("post_purchase_logs", []),
        },
        "rebuttal_narrative": dispute.rebuttal_narrative,
        "rebuttal_source": dispute.rebuttal_source,
    }


def generate_representment_pdf(manifest: Dict[str, Any]) -> bytes:
    """Render a clean, bank-ready Representment Evidence Packet PDF using ReportLab."""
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
    story.append(Paragraph("ARBITRATE AI — CHARGEBACK REPRESENTMENT PACKET", title_style))
    story.append(
        Paragraph(
            f"Packet ID: <b>{manifest['packet_id']}</b> | Generated: {manifest['generated_at']} | "
            f"Recommendation: <b>{manifest['merchant_recommendation']}</b>",
            body_style,
        )
    )
    story.append(Spacer(1, 10))

    # Summary Table
    overview_data = [
        ["Dispute ID", manifest["dispute_id"], "Order ID", manifest["order_id"]],
        ["Reason Code", summary.get("reason_code", ""), "Amount", f"{summary.get('currency', 'USD')} {summary.get('claimed_amount', 0):.2f}"],
        ["Customer", customer.get("name", "N/A"), "Email", customer.get("email", "N/A")],
        ["Contradiction Score", f"{manifest['contradiction_score']} / 100", "Risk Classification", manifest["risk_level"]],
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
    story.append(Paragraph(summary.get("buyer_claim", "No claim text provided."), body_style))

    story.append(Paragraph("2. Merchant Rebuttal Statement", h2_style))
    for para in (manifest.get("rebuttal_narrative") or "").split("\n"):
        if para.strip():
            story.append(Paragraph(para.strip(), body_style))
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
                Paragraph(flag.get("summary", ""), body_style),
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
                Paragraph(event.get("detail", ""), body_style),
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

    doc.build(story)
    return buffer.getvalue()
