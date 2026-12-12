"""Tests for JWT auth, tenant scoping, Redis wiring, gateway adapters, evidence uploads, and analytics."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_roadmap_features.db"
os.environ["GOOGLE_API_KEY"] = ""

from app.config import get_settings  # noqa: E402
from app.db.session import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security.webhook_auth import compute_webhook_signature  # noqa: E402
from app.services import redis_service  # noqa: E402
from app.services.gateway_adapters import get_gateway_adapter  # noqa: E402
from app.services.seed_demo import seed_demo_data  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, run_pipeline=True)
    finally:
        db.close()
    redis_service._MEMORY_IDEM_CACHE.clear()
    redis_service._MEMORY_RATE_WINDOWS.clear()
    yield
    Base.metadata.drop_all(bind=engine)


def test_jwt_auth_and_multi_tenant_isolation():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # Unauthenticated requests must be rejected with 401
            for path in ("/api/v1/disputes", "/api/v1/gateways", "/api/v1/orders", "/api/v1/analytics/summary"):
                res = await client.get(path)
                assert res.status_code == 401

            # Login as seeded demo merchant
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": "ops@factum-merchant.io", "password": "factum-demo-2026"},
            )
            assert login_res.status_code == 200
            demo_token = login_res.json()["access_token"]
            refresh_tok = login_res.json()["refresh_token"]

            me_res = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {demo_token}"})
            assert me_res.status_code == 200
            assert me_res.json()["merchant_id"] == "merch_default"

            refresh_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
            assert refresh_res.status_code == 200
            assert refresh_res.json()["access_token"]

            # Register an isolated second merchant
            reg_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "risk@tenant-b.io",
                    "password": "secure-password-123",
                    "merchant_name": "Tenant B Commerce",
                },
            )
            assert reg_res.status_code == 201
            tenant_b_token = reg_res.json()["access_token"]
            b_headers = {"Authorization": f"Bearer {tenant_b_token}"}

            # Tenant B cannot see Tenant A's disputes, gateways, or orders
            b_disputes = await client.get("/api/v1/disputes", headers=b_headers)
            assert b_disputes.status_code == 200
            assert b_disputes.json() == []

            b_detail = await client.get("/api/v1/disputes/DSP-2026-1001", headers=b_headers)
            assert b_detail.status_code == 404

    asyncio.run(_run())


def test_redis_readiness_rate_limit_and_queue(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.kv = {}
            self.lists = {}

        def ping(self):
            return True

        def get(self, key):
            return self.kv.get(key)

        def setex(self, key, ttl, val):
            self.kv[key] = val

        def lpush(self, key, val):
            self.lists.setdefault(key, []).insert(0, val)

        def rpop(self, key):
            lst = self.lists.get(key, [])
            return lst.pop() if lst else None

    fake = FakeRedis()
    monkeypatch.setattr(redis_service, "get_redis_client", lambda: fake)
    assert redis_service.ping_redis() is True

    # Redis queue roundtrip
    assert redis_service.enqueue_arbitration_job("DSP-QUEUE-1") is True
    assert redis_service.dequeue_arbitration_job() == "DSP-QUEUE-1"
    assert redis_service.dequeue_arbitration_job() is None

    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            ready = await client.get("/ready")
            assert ready.status_code == 200
            assert ready.json()["checks"]["redis"] == "ok"

            # Sliding-window rate limit check (in-memory fallback when pipeline not on FakeRedis)
            settings = get_settings()
            monkeypatch.setattr(settings, "WEBHOOK_RATE_LIMIT_PER_MIN", 2)
            body = json.dumps(
                {
                    "dispute_id": "DSP-RL-1",
                    "order_id": "ORD-90412",
                    "gateway_provider": "mock",
                    "reason_code": "10.4_UNAUTHORIZED",
                    "buyer_claim": "Rate limit test claim.",
                    "claimed_amount": 50.0,
                    "currency": "USD",
                }
            ).encode("utf-8")
            ts = str(int(time.time()))
            sig = compute_webhook_signature(body, ts)
            headers = {"X-Arbitrate-Signature": f"t={ts},v1={sig}"}

            r1 = await client.post("/api/v1/webhooks/disputes", content=body, headers=headers)
            r2 = await client.post("/api/v1/webhooks/disputes", content=body, headers=headers)
            r3 = await client.post("/api/v1/webhooks/disputes", content=body, headers=headers)
            assert r1.status_code == 201
            assert r2.status_code == 201
            assert r3.status_code == 429

    asyncio.run(_run())


def test_gateway_adapters_normalization_and_sync():
    stripe_payload = {
        "data": {
            "object": {
                "id": "dp_stripe_99",
                "amount": 48900,
                "currency": "usd",
                "reason": "fraudulent",
                "metadata": {"order_id": "ORD-90412"},
            }
        }
    }
    norm_s = get_gateway_adapter("stripe").normalize_webhook(stripe_payload)
    assert norm_s.dispute_id == "dp_stripe_99"
    assert norm_s.reason_code == "10.4_UNAUTHORIZED"
    assert norm_s.claimed_amount == 489.0

    razorpay_payload = {
        "payload": {
            "dispute": {
                "entity": {
                    "id": "disp_rzp_01",
                    "order_id": "ORD-90412",
                    "amount": 25000,
                    "currency": "INR",
                    "reason_code": "13.1_ITEM_NOT_RECEIVED",
                    "comments": "Item not delivered",
                }
            }
        }
    }
    norm_r = get_gateway_adapter("razorpay").normalize_webhook(razorpay_payload)
    assert norm_r.dispute_id == "disp_rzp_01"
    assert norm_r.gateway_provider == "razorpay"

    paypal_payload = {
        "resource": {
            "dispute_id": "PP-D-7788",
            "reason": "MERCHANDISE_OR_SERVICE_NOT_RECEIVED",
            "dispute_amount": {"value": "129.50", "currency_code": "USD"},
            "disputed_transactions": [{"seller_transaction_id": "ORD-90412"}],
        }
    }
    norm_p = get_gateway_adapter("paypal").normalize_webhook(paypal_payload)
    assert norm_p.dispute_id == "PP-D-7788"
    assert norm_p.reason_code == "13.1_ITEM_NOT_RECEIVED"

    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": "ops@factum-merchant.io", "password": "factum-demo-2026"},
            )
            headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
            sync_res = await client.get("/api/v1/gateways/gw_stripe_prod/orders/ORD-90412/sync", headers=headers)
            assert sync_res.status_code == 200
            assert sync_res.json()["source"] == "stripe_sandbox_adapter"

    asyncio.run(_run())


def test_evidence_upload_outcome_tracking_and_analytics():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": "ops@factum-merchant.io", "password": "factum-demo-2026"},
            )
            headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

            # Upload POD PDF evidence
            sample_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
            upload_res = await client.post(
                "/api/v1/disputes/DSP-2026-1001/evidence",
                headers=headers,
                json={
                    "filename": "ups_pod_signed.pdf",
                    "content_type": "application/pdf",
                    "evidence_type": "pod_pdf",
                    "description": "Signed UPS delivery receipt",
                    "content_base64": base64.b64encode(sample_pdf).decode("ascii"),
                },
            )
            assert upload_res.status_code == 201
            uploaded = upload_res.json()["uploaded_evidence"]
            assert len(uploaded) == 1
            assert uploaded[0]["filename"] == "ups_pod_signed.pdf"
            assert len(upload_res.json()["packet_manifest"]["uploaded_evidence"]) == 1

            # Submit representment
            sub_res = await client.post(
                "/api/v1/disputes/DSP-2026-1001/submit",
                headers=headers,
                json={"notes": "Submitted to Stripe portal"},
            )
            assert sub_res.status_code == 200
            assert sub_res.json()["status"] == "submitted"
            assert sub_res.json()["submitted_at"] is not None

            # Record WON and LOST outcomes
            won_res = await client.post(
                "/api/v1/disputes/DSP-2026-1001/outcome",
                headers=headers,
                json={"outcome": "WON", "notes": "Bank ruled in merchant favor"},
            )
            assert won_res.status_code == 200
            assert won_res.json()["outcome_status"] == "WON"

            lost_res = await client.post(
                "/api/v1/disputes/DSP-2026-1002/outcome",
                headers=headers,
                json={"outcome": "LOST", "notes": "Insufficient signature"},
            )
            assert lost_res.status_code == 200
            assert lost_res.json()["outcome_status"] == "LOST"

            # Analytics summary
            analytics = await client.get("/api/v1/analytics/summary", headers=headers)
            assert analytics.status_code == 200
            body = analytics.json()
            assert body["outcomes"]["won"] == 1
            assert body["outcomes"]["lost"] == 1
            assert body["overall_win_rate"] == 50.0
            assert body["total_recovered_revenue"] > 0
            assert len(body["win_rate_by_reason_code"]) >= 1
            assert len(body["rule_calibration"]) >= 1

    asyncio.run(_run())


def test_security_hardening():
    import hashlib
    import hmac
    from app.config import Settings

    # 1. Production secret guard rejects dev defaults
    with pytest.raises(ValueError, match="must be overridden in production"):
        Settings(ENVIRONMENT="production")

    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": "ops@factum-merchant.io", "password": "factum-demo-2026"},
            )
            assert login_res.status_code == 200
            access_tok = login_res.json()["access_token"]
            refresh_tok = login_res.json()["refresh_token"]
            headers = {"Authorization": f"Bearer {access_tok}"}

            # 2. Refresh token rotation invalidates old refresh token
            ref1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
            assert ref1.status_code == 200
            new_refresh = ref1.json()["refresh_token"]

            ref_replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
            assert ref_replay.status_code == 401

            # Logout revokes the new refresh token
            logout_res = await client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
            assert logout_res.status_code == 204
            ref_after_logout = await client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
            assert ref_after_logout.status_code == 401

            # 3. Query-string ?token= is rejected on packet downloads
            q_pdf = await client.get(f"/api/v1/disputes/DSP-2026-1001/packet/pdf?token={access_tok}")
            assert q_pdf.status_code == 401

            # 4. Upload rejects disallowed MIME type and spoofed magic bytes
            bad_mime = await client.post(
                "/api/v1/disputes/DSP-2026-1001/evidence",
                headers=headers,
                json={
                    "filename": "payload.html",
                    "content_type": "text/html",
                    "evidence_type": "other",
                    "content_base64": base64.b64encode(b"<script>alert(1)</script>").decode("ascii"),
                },
            )
            assert bad_mime.status_code == 415

            bad_magic = await client.post(
                "/api/v1/disputes/DSP-2026-1001/evidence",
                headers=headers,
                json={
                    "filename": "fake.pdf",
                    "content_type": "application/pdf",
                    "evidence_type": "pod_pdf",
                    "content_base64": base64.b64encode(b"NOT_A_REAL_PDF").decode("ascii"),
                },
            )
            assert bad_magic.status_code == 400

            # 5. Provider-native Razorpay signature verification
            rzp_body = json.dumps(
                {
                    "payload": {
                        "dispute": {
                            "entity": {
                                "id": "DSP-RZP-SEC-1",
                                "order_id": "ORD-90412",
                                "amount": 48900,
                                "currency": "INR",
                                "reason_code": "10.4_UNAUTHORIZED",
                                "comments": "Razorpay native sig test",
                            }
                        }
                    }
                }
            ).encode("utf-8")
            bad_rzp = await client.post(
                "/api/v1/webhooks/disputes/razorpay",
                content=rzp_body,
                headers={"X-Razorpay-Signature": "0" * 64},
            )
            assert bad_rzp.status_code == 401

            secret = get_settings().WEBHOOK_HMAC_SECRET
            valid_rzp_sig = hmac.new(secret.encode("utf-8"), rzp_body, hashlib.sha256).hexdigest()
            ok_rzp = await client.post(
                "/api/v1/webhooks/disputes/razorpay",
                content=rzp_body,
                headers={"X-Razorpay-Signature": valid_rzp_sig},
            )
            assert ok_rzp.status_code == 201

    asyncio.run(_run())


def test_pii_masking_security_headers_and_bruteforce_lockout():
    async def _run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # 1. Weak password rejected on registration
            weak_reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "weak@store.io",
                    "password": "abcdef",
                    "merchant_name": "Weak Store",
                },
            )
            assert weak_reg.status_code == 422

            # 2. Login and verify security headers + Cache-Control: no-store
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": "ops@factum-merchant.io", "password": "factum-demo-2026"},
            )
            assert login_res.status_code == 200
            assert login_res.headers.get("X-Content-Type-Options") == "nosniff"
            assert login_res.headers.get("X-Frame-Options") == "DENY"
            assert login_res.headers.get("Cache-Control") == "no-store"

            headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

            # 3. GET /orders list masks customer email, IP, and street address
            orders_res = await client.get("/api/v1/orders?limit=10", headers=headers)
            assert orders_res.status_code == 200
            orders = orders_res.json()
            assert len(orders) >= 1
            for o in orders:
                assert "***@" in o["customer_email"]
                assert o["checkout_ip"].endswith(".x.x") or o["checkout_ip"] == "***"
                assert o["shipping_address"].startswith("***")

            # 4. Per-email brute-force lockout after 10 failed attempts
            for _ in range(10):
                fail = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "victim@merchant.io", "password": "wrongpassword1"},
                )
                assert fail.status_code == 401
            locked = await client.post(
                "/api/v1/auth/login",
                json={"email": "victim@merchant.io", "password": "wrongpassword1"},
            )
            assert locked.status_code == 429

    asyncio.run(_run())
