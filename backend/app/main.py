"""FastAPI application entrypoint for Arbitrate AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_disputes, routes_gateways, routes_orders, routes_simulator
from app.config import get_settings
from app.db.models import GatewayConnector
from app.db.session import SessionLocal, init_db
from app.messaging.consumer import KafkaDisputeConsumer
from app.messaging.producer import get_kafka_producer
from app.services.seed_demo import seed_demo_data

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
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


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Merchant Chargeback & Friendly-Fraud Arbitrator",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "gemini_configured": bool(settings.GOOGLE_API_KEY),
    }


app.include_router(routes_gateways.router, prefix="/api/v1")
app.include_router(routes_orders.router, prefix="/api/v1")
app.include_router(routes_disputes.router, prefix="/api/v1")
app.include_router(routes_simulator.router, prefix="/api/v1")
