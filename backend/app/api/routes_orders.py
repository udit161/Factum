"""Monitored orders routes."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.db.models import GatewayConnector, MerchantUser, OrderRecord
from app.db.session import get_db
from app.schemas.order import OrderCreate, OrderRead
from app.security.auth import get_current_merchant
from app.security.pii import mask_address, mask_email, mask_ip
from app.services.redis_service import enforce_rate_limit

router = APIRouter(prefix="/orders", tags=["Orders"])


def _serialize_masked_order(o: OrderRecord) -> OrderRead:
    data = OrderRead.model_validate(o).model_dump()
    data["customer_email"] = mask_email(o.customer_email)
    data["checkout_ip"] = mask_ip(o.checkout_ip)
    data["shipping_address"] = mask_address(o.shipping_address)
    return OrderRead(**data)


@router.get("", response_model=List[OrderRead])
def list_orders(
    request: Request,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    enforce_rate_limit(request, f"orders_list:{current_user.merchant_id}", limit=120, window_seconds=60)
    orders = (
        db.query(OrderRecord)
        .filter(OrderRecord.merchant_id == current_user.merchant_id)
        .order_by(OrderRecord.purchased_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_serialize_masked_order(o) for o in orders]


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    order = (
        db.query(OrderRecord)
        .filter(OrderRecord.order_id == order_id, OrderRecord.merchant_id == current_user.merchant_id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
):
    if db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order ID already exists")
    if (
        not db.query(GatewayConnector)
        .filter(GatewayConnector.id == payload.gateway_id, GatewayConnector.merchant_id == current_user.merchant_id)
        .first()
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gateway connector not found")

    order = OrderRecord(**payload.model_dump(), merchant_id=current_user.merchant_id)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order
