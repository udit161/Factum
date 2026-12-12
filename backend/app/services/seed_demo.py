"""Realistic demo data seeder for Arbitrate AI."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict

from sqlalchemy.orm import Session

from app.agents.graph import run_arbitration_pipeline
from app.db.models import DisputeCase, GatewayConnector, MerchantUser, OrderRecord
from app.security.auth import hash_password
from app.security.crypto import EnvelopeCryptoService


def seed_demo_data(db: Session, run_pipeline: bool = True) -> Dict[str, int]:
    """Seed realistic gateways, orders, and disputes idempotently."""
    now = datetime.now(timezone.utc)
    crypto = EnvelopeCryptoService()

    demo_users = [
        {
            "id": "usr_demo_factum",
            "email": "ops@factum-merchant.io",
            "merchant_id": "merch_default",
            "merchant_name": "Factum Demo Store",
            "role": "Lead Risk Officer",
            "password": "factum-demo-2026",
        },
        {
            "id": "usr_demo_stripe",
            "email": "billing@stripe-merchant.io",
            "merchant_id": "merch_default",
            "merchant_name": "Stripe US Merchant",
            "role": "Stripe Connected",
            "password": "factum-demo-2026",
        },
        {
            "id": "usr_demo_razorpay",
            "email": "ops@razorpay-merchant.in",
            "merchant_id": "merch_default",
            "merchant_name": "Razorpay Merchant IN",
            "role": "Razorpay Connected",
            "password": "factum-demo-2026",
        },
    ]
    for u in demo_users:
        if not db.query(MerchantUser).filter(MerchantUser.email == u["email"]).first():
            db.add(
                MerchantUser(
                    id=u["id"],
                    email=u["email"],
                    merchant_id=u["merchant_id"],
                    merchant_name=u["merchant_name"],
                    role=u["role"],
                    password_hash=hash_password(u["password"]),
                    is_active=True,
                )
            )
    db.commit()

    created_gateways = 0
    created_orders = 0
    created_disputes = 0

    gateways_spec = [
        {
            "id": "gw_stripe_prod",
            "name": "Stripe US Merchant",
            "provider": "stripe",
            "environment": "sandbox",
            "credentials": {"api_key": "sk_test_51ArbitrateMock982341", "webhook_secret": "whsec_stripe_992817"},
        },
        {
            "id": "gw_mock_sim",
            "name": "Factum Mock Gateway",
            "provider": "mock",
            "environment": "sandbox",
            "credentials": {"merchant_id": "merch_arbitrate_001", "api_secret": "mock_sec_77441122"},
        },
    ]

    for spec in gateways_spec:
        if not db.query(GatewayConnector).filter(GatewayConnector.id == spec["id"]).first():
            gw = GatewayConnector(
                id=spec["id"],
                name=spec["name"],
                provider=spec["provider"],
                environment=spec["environment"],
                status="connected",
                encrypted_credentials=crypto.encrypt_credentials(spec["credentials"]),
                masked_preview=crypto.mask_credentials(spec["credentials"]),
            )
            db.add(gw)
            created_gateways += 1
    db.commit()

    orders_spec = [
        {
            "order_id": "ORD-90412",
            "gateway_id": "gw_stripe_prod",
            "customer_id": "CUST-4401",
            "customer_name": "Marcus Vance",
            "customer_email": "marcus.vance@example.com",
            "amount": 489.00,
            "currency": "USD",
            "product_name": "ProStudio Audio Interface + Cloud DAW License",
            "product_type": "physical_and_digital",
            "checkout_ip": "73.162.44.19",
            "checkout_location": "Austin, TX, US",
            "device_fingerprint": "fp_macbook_pro_99a1c",
            "historical_ips": ["73.162.44.19", "73.162.44.22"],
            "historical_devices": ["fp_macbook_pro_99a1c", "fp_iphone_15_33b2"],
            "otp_verified": True,
            "three_ds_status": "3ds2_verified",
            "avs_result": "full_match",
            "cvv_match": True,
            "shipping_address": "1408 Congress Ave, Austin, TX 78701",
            "courier_name": "UPS Express",
            "tracking_number": "1Z999AA10123456784",
            "delivery_status": "delivered",
            "delivered_at": now - timedelta(days=6),
            "delivery_proof": {
                "signed_by": "M. VANCE",
                "gps_coords": "30.2747,-97.7404",
                "photo_url": "https://cdn.arbitrate.local/pod/1Z999AA10123456784.jpg",
            },
            "post_purchase_logs": [
                {
                    "timestamp": (now - timedelta(days=5, hours=14)).isoformat(),
                    "event_type": "license_activation",
                    "detail": "Activated Cloud DAW License key on desktop app",
                    "ip": "73.162.44.19",
                    "device_fingerprint": "fp_macbook_pro_99a1c",
                },
                {
                    "timestamp": (now - timedelta(days=3, hours=9)).isoformat(),
                    "event_type": "app_session",
                    "detail": "42-minute studio export session completed",
                    "ip": "73.162.44.19",
                    "device_fingerprint": "fp_macbook_pro_99a1c",
                },
            ],
            "purchased_at": now - timedelta(days=8),
        },
        {
            "order_id": "ORD-90488",
            "gateway_id": "gw_mock_sim",
            "customer_id": "CUST-5120",
            "customer_name": "Elena Rostova",
            "customer_email": "elena.rostova@example.com",
            "amount": 1249.50,
            "currency": "USD",
            "product_name": "AeroBook 14 Ultralight Workstation",
            "product_type": "physical",
            "checkout_ip": "104.28.191.12",
            "checkout_location": "Seattle, WA, US",
            "device_fingerprint": "fp_win11_edge_77d4",
            "historical_ips": ["104.28.191.12"],
            "historical_devices": ["fp_win11_edge_77d4"],
            "otp_verified": True,
            "three_ds_status": "challenge_pass",
            "avs_result": "full_match",
            "cvv_match": True,
            "shipping_address": "400 Broad St, Apt 8B, Seattle, WA 98109",
            "courier_name": "FedEx Priority",
            "tracking_number": "774920184920",
            "delivery_status": "delivered",
            "delivered_at": now - timedelta(days=4),
            "delivery_proof": {
                "signed_by": "E. ROSTOVA",
                "gps_coords": "47.6205,-122.3493",
                "photo_url": "https://cdn.arbitrate.local/pod/774920184920.jpg",
            },
            "post_purchase_logs": [
                {
                    "timestamp": (now - timedelta(days=3, hours=18)).isoformat(),
                    "event_type": "device_telemetry_ping",
                    "detail": "Registered AeroBook serial #AB14-9981 to customer warranty portal",
                    "ip": "104.28.191.12",
                    "device_fingerprint": "fp_win11_edge_77d4",
                }
            ],
            "purchased_at": now - timedelta(days=7),
        },
        {
            "order_id": "ORD-90531",
            "gateway_id": "gw_stripe_prod",
            "customer_id": "CUST-6899",
            "customer_name": "Devon Mercer",
            "customer_email": "devon.mercer@example.com",
            "amount": 329.00,
            "currency": "USD",
            "product_name": "Noise-Canceling Studio Headphones",
            "product_type": "physical",
            "checkout_ip": "185.220.101.45",
            "checkout_location": "Frankfurt, DE (VPN/Exit Node)",
            "device_fingerprint": "fp_unknown_linux_01x",
            "historical_ips": ["98.14.201.88"],
            "historical_devices": ["fp_ios_safari_88a1"],
            "otp_verified": False,
            "three_ds_status": "not_enrolled",
            "avs_result": "mismatch",
            "cvv_match": False,
            "shipping_address": "880 Market St, San Francisco, CA 94102",
            "courier_name": "DHL",
            "tracking_number": "DHL-551029384",
            "delivery_status": "in_transit",
            "delivered_at": None,
            "delivery_proof": {},
            "post_purchase_logs": [],
            "purchased_at": now - timedelta(days=2),
        },
    ]

    for o in orders_spec:
        if not db.query(OrderRecord).filter(OrderRecord.order_id == o["order_id"]).first():
            db.add(OrderRecord(**o))
            created_orders += 1
    db.commit()

    disputes_spec = [
        {
            "dispute_id": "DSP-2026-1001",
            "order_id": "ORD-90412",
            "gateway_provider": "stripe",
            "reason_code": "10.4_UNAUTHORIZED",
            "reason_category": "unauthorized",
            "buyer_claim": "Cardholder states they never authorized this $489.00 purchase and do not recognize the merchant.",
            "claimed_amount": 489.00,
            "currency": "USD",
            "disputed_at": now - timedelta(hours=12),
        },
        {
            "dispute_id": "DSP-2026-1002",
            "order_id": "ORD-90488",
            "gateway_provider": "mock",
            "reason_code": "13.1_ITEM_NOT_RECEIVED",
            "reason_category": "item_not_received",
            "buyer_claim": "Customer claims the AeroBook 14 package never arrived at their Seattle address.",
            "claimed_amount": 1249.50,
            "currency": "USD",
            "disputed_at": now - timedelta(hours=8),
        },
        {
            "dispute_id": "DSP-2026-1003",
            "order_id": "ORD-90531",
            "gateway_provider": "stripe",
            "reason_code": "10.4_UNAUTHORIZED",
            "reason_category": "unauthorized",
            "buyer_claim": "Cardholder reports unauthorized transaction from unrecognized overseas IP.",
            "claimed_amount": 329.00,
            "currency": "USD",
            "disputed_at": now - timedelta(hours=3),
        },
    ]

    for d in disputes_spec:
        if not db.query(DisputeCase).filter(DisputeCase.dispute_id == d["dispute_id"]).first():
            db.add(DisputeCase(**d))
            created_disputes += 1
            db.commit()
            if run_pipeline:
                run_arbitration_pipeline(db, d["dispute_id"])

    return {
        "gateways_created": created_gateways,
        "orders_created": created_orders,
        "disputes_created": created_disputes,
    }
