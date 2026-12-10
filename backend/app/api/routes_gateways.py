"""Gateway connector routes with AES-256-GCM credential encryption at rest."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import GatewayConnector
from app.db.session import get_db
from app.schemas.order import GatewayCreate, GatewayRead
from app.security.crypto import EnvelopeCryptoService

router = APIRouter(prefix="/gateways", tags=["Gateways"])


@router.get("", response_model=List[GatewayRead])
def list_gateways(db: Session = Depends(get_db)):
    return db.query(GatewayConnector).order_by(GatewayConnector.created_at.desc()).all()


@router.post("", response_model=GatewayRead, status_code=status.HTTP_201_CREATED)
def connect_gateway(payload: GatewayCreate, db: Session = Depends(get_db)):
    crypto = EnvelopeCryptoService()
    encrypted = crypto.encrypt_credentials(payload.credentials)
    masked = crypto.mask_credentials(payload.credentials)

    gw = GatewayConnector(
        id=f"gw_{payload.provider}_{uuid.uuid4().hex[:8]}",
        name=payload.name,
        provider=payload.provider,
        provider_name=payload.provider,
        environment=payload.environment,
        status="connected",
        encrypted_credentials=encrypted,
        key_iv=encrypted.get("data_nonce", ""),
        masked_preview=masked,
    )
    db.add(gw)
    db.commit()
    db.refresh(gw)
    return gw


@router.delete("/{gateway_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_gateway(gateway_id: str, db: Session = Depends(get_db)):
    gw = db.query(GatewayConnector).filter(GatewayConnector.id == gateway_id).first()
    if gw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gateway not found")
    db.delete(gw)
    db.commit()
