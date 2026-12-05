"""Monitored orders routes."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import GatewayConnector, OrderRecord
from app.db.session import get_db
from app.schemas.order import OrderCreate, OrderRead

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=List[OrderRead])
def list_orders(db: Session = Depends(get_db)):
    return db.query(OrderRecord).order_by(OrderRecord.purchased_at.desc()).all()


@router.get("/{order_id}", response_model=OrderRead)
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(OrderRecord).filter(OrderRecord.order_id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    if db.query(OrderRecord).filter(OrderRecord.order_id == payload.order_id).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order ID already exists")
    if not db.query(GatewayConnector).filter(GatewayConnector.id == payload.gateway_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gateway connector not found")

    order = OrderRecord(**payload.model_dump())
    db.add(order)
    db.commit()
    db.refresh(order)
    return order
