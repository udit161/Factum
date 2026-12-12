"""Gateway connector routes with AES-256-GCM credential encryption at rest."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import GatewayConnector, MerchantUser
from app.db.session import get_db
from app.schemas.order import GatewayCreate, GatewayRead
from app.security.auth import get_current_merchant
from app.security.crypto import EnvelopeCryptoService
from app.services.gateway_adapters import get_gateway_adapter

router = APIRouter(prefix="/gateways", tags=["Gateways"])


@router.get("", response_model=List[GatewayRead])
def list_gateways(
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    return (
        db.query(GatewayConnector)
        .filter(GatewayConnector.merchant_id == current_user.merchant_id)
        .order_by(GatewayConnector.created_at.desc())
        .all()
    )


@router.post("", response_model=GatewayRead, status_code=status.HTTP_201_CREATED)
def connect_gateway(
    payload: GatewayCreate,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    crypto = EnvelopeCryptoService()
    encrypted = crypto.encrypt_credentials(payload.credentials)
    masked = crypto.mask_credentials(payload.credentials)

    gw = GatewayConnector(
        id=f"gw_{payload.provider}_{uuid.uuid4().hex[:8]}",
        merchant_id=current_user.merchant_id,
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
def delete_gateway(
    gateway_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    gw = (
        db.query(GatewayConnector)
        .filter(GatewayConnector.id == gateway_id, GatewayConnector.merchant_id == current_user.merchant_id)
        .first()
    )
    if gw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gateway not found")
    db.delete(gw)
    db.commit()


@router.get("/{gateway_id}/orders/{order_id}/sync")
def sync_gateway_order_metadata(
    gateway_id: str,
    order_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    """Decrypt gateway credentials via EnvelopeCryptoService and fetch live order metadata."""
    gw = (
        db.query(GatewayConnector)
        .filter(GatewayConnector.id == gateway_id, GatewayConnector.merchant_id == current_user.merchant_id)
        .first()
    )
    if gw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gateway not found")
    adapter = get_gateway_adapter(gw.provider)
    return adapter.fetch_order_metadata(gw, order_id)
