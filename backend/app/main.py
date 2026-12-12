"""FastAPI application entrypoint for Factum."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import routes_analytics, routes_auth, routes_disputes, routes_gateways, routes_orders, routes_simulator
from app.config import get_settings
from app.db.models import GatewayConnector
from app.db.session import SessionLocal, init_db
from app.messaging.consumer import KafkaDisputeConsumer
from app.messaging.producer import get_kafka_producer
from app.security.pii import PIIRedactingFilter
from app.services.redis_service import ping_redis
from app.services.seed_demo import seed_demo_data

logger = logging.getLogger(__name__)
logging.getLogger().addFilter(PIIRedactingFilter())
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    Path(settings.PACKET_STORAGE_DIR).mkdir(parents=True, exist_ok=True)

    db = SessionLocal()
    try:
        if db.query(GatewayConnector).count() == 0:
            seed_demo_data(db, run_pipeline=True)
    finally:
        db.close()

    producer = get_kafka_producer()
    consumer = KafkaDisputeConsumer(producer=producer)
    if settings.KAFKA_ENABLED:
        await producer.start()
        await consumer.start()

    try:
        yield
    finally:
        if settings.KAFKA_ENABLED:
            await consumer.stop()
            await producer.stop()


_is_prod = settings.ENVIRONMENT.strip().lower() == "production"

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Merchant Chargeback & Friendly-Fraud Arbitrator",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Arbitrate-Signature",
        "X-Idempotency-Key",
        "Stripe-Signature",
        "X-Razorpay-Signature",
    ],
)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "detail": str(exc.detail),
            "status_code": exc.status_code,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    safe_errors = [
        {"loc": list(err.get("loc", [])), "msg": err.get("msg", "Invalid value"), "type": err.get("type", "value_error")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "validation_error",
            "detail": safe_errors,
            "status_code": status.HTTP_422_UNPROCESSABLE_ENTITY,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled application error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "internal_server_error",
            "detail": "An unexpected internal error occurred.",
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
        },
    )


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness probe."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "gemini_configured": bool(settings.GOOGLE_API_KEY),
    }


@app.get("/ready", tags=["Health"])
async def readiness_check():
    """Readiness probe verifying database, Redis, and optional Kafka connectivity."""
    db_ok = False
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning("Readiness DB check failed: %s", type(exc).__name__)
    finally:
        db.close()

    redis_ping = ping_redis()
    if redis_ping:
        redis_status = "ok"
        redis_ok = True
    elif settings.REDIS_REQUIRED:
        redis_status = "error"
        redis_ok = False
    else:
        redis_status = "unavailable_fallback"
        redis_ok = True

    kafka_status = "disabled"
    kafka_ok = True
    if settings.KAFKA_ENABLED:
        producer = get_kafka_producer()
        if getattr(producer, "_started", False) and getattr(producer, "_producer", None) is not None:
            kafka_status = "connected"
        else:
            kafka_status = "disconnected"
            kafka_ok = False

    ready = db_ok and redis_ok and kafka_ok
    payload = {
        "status": "ready" if ready else "not_ready",
        "service": settings.APP_NAME,
        "checks": {
            "database": "ok" if db_ok else "error",
            "redis": redis_status,
            "kafka": kafka_status,
        },
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )


for prefix in ("/api/v1", "/api"):
    app.include_router(routes_auth.router, prefix=prefix)
    app.include_router(routes_analytics.router, prefix=prefix)
    app.include_router(routes_gateways.router, prefix=prefix)
    app.include_router(routes_orders.router, prefix=prefix)
    app.include_router(routes_disputes.router, prefix=prefix)
    app.include_router(routes_simulator.router, prefix=prefix)
