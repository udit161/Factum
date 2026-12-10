"""Idempotent startup and CLI database seeder (`python -m app.db.seed`)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Dict

from app.config import get_settings
from app.db.models import DisputeCase, RepresentmentPacketRecord
from app.db.session import SessionLocal, init_db, init_db_async
from app.services.seed_demo import seed_demo_data


def seed_database(run_pipeline: bool = True) -> Dict[str, int]:
    """Idempotently initialize tables and seed gateways, monitored orders, disputes, and packet records."""
    init_db()
    settings = get_settings()
    Path(settings.PACKET_STORAGE_DIR).mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        summary = seed_demo_data(db, run_pipeline=run_pipeline)

        # Populate structured JSON columns & RepresentmentPacketRecord rows idempotently
        packets_created = 0
        for dispute in db.query(DisputeCase).all():
            if not dispute.idempotency_key:
                dispute.idempotency_key = f"idem_{dispute.dispute_id}"
            manifest = dispute.packet_manifest or {}
            if manifest and not dispute.verdict_leaning:
                dispute.verdict_leaning = manifest.get("verdict_leaning", "pending")
            if dispute.agent_trace and not dispute.agent_trace_json:
                dispute.agent_trace_json = dispute.agent_trace
            if dispute.rebuttal_narrative and not dispute.rebuttal_json:
                dispute.rebuttal_json = {
                    "executive_summary": manifest.get("executive_summary", ""),
                    "rebuttal_narrative": dispute.rebuttal_narrative,
                    "rebuttal_source": dispute.rebuttal_source,
                }

            if dispute.order:
                order = dispute.order
                if not order.telemetry_json:
                    order.telemetry_json = {
                        "checkout_ip": order.checkout_ip,
                        "checkout_location": order.checkout_location,
                        "device_fingerprint": order.device_fingerprint,
                        "historical_ips": order.historical_ips,
                        "historical_devices": order.historical_devices,
                    }
                if not order.auth_json:
                    order.auth_json = {
                        "otp_verified": order.otp_verified,
                        "three_ds_status": order.three_ds_status,
                        "avs_result": order.avs_result,
                        "cvv_match": order.cvv_match,
                    }
                if not order.fulfillment_json:
                    order.fulfillment_json = {
                        "courier_name": order.courier_name,
                        "tracking_number": order.tracking_number,
                        "delivery_status": order.delivery_status,
                        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
                        "delivery_proof": order.delivery_proof,
                    }
                if not order.usage_logs_json:
                    order.usage_logs_json = order.post_purchase_logs or []

            if dispute.gateway_provider and dispute.order and dispute.order.gateway:
                gw = dispute.order.gateway
                if not gw.provider_name:
                    gw.provider_name = gw.provider
                if not gw.key_iv and isinstance(gw.encrypted_credentials, dict):
                    gw.key_iv = gw.encrypted_credentials.get("data_nonce", "")

            packet_id = f"PKT-{dispute.dispute_id}"
            if manifest and not db.query(RepresentmentPacketRecord).filter(RepresentmentPacketRecord.packet_id == packet_id).first():
                db.add(
                    RepresentmentPacketRecord(
                        packet_id=packet_id,
                        dispute_id=dispute.dispute_id,
                        pdf_path=str(Path(settings.PACKET_STORAGE_DIR) / f"representment_{dispute.dispute_id}.pdf"),
                        manifest_json=manifest,
                    )
                )
                packets_created += 1

        db.commit()
        return {**summary, "packets_created": packets_created}
    finally:
        db.close()


async def seed_database_async(run_pipeline: bool = True) -> Dict[str, int]:
    """Async wrapper for CLI/startup usage."""
    await init_db_async()
    return await asyncio.to_thread(seed_database, run_pipeline)


if __name__ == "__main__":  # pragma: no cover
    result = asyncio.run(seed_database_async(run_pipeline=True))
    print(f"Seeded database: {result}")
