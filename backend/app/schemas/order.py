from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class GatewayCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    provider: str = Field(..., pattern="^(stripe|adyen|razorpay|paypal|mock)$")
    environment: str = Field(default="sandbox", pattern="^(sandbox|production)$")
    credentials: Dict[str, str] = Field(
        ...,
        description="Gateway API credentials (encrypted at rest with AES-256-GCM)",
    )


class GatewayRead(BaseModel):
    id: str
    name: str
    provider: str
    environment: str
    status: str
    masked_preview: Dict[str, str]
    encryption_algorithm: str = "AES-256-GCM"
    webhook_endpoint: str
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderCreate(BaseModel):
    order_id: str
    gateway_id: str
    customer_id: str
    customer_name: str
    customer_email: str
    amount: float
    currency: str = "USD"
    product_name: str
    product_type: str = "physical_and_digital"
    checkout_ip: str
    checkout_location: str
    device_fingerprint: str
    historical_ips: List[str] = Field(default_factory=list)
    historical_devices: List[str] = Field(default_factory=list)
    otp_verified: bool = False
    three_ds_status: str = "not_enrolled"
    avs_result: str = "unavailable"
    cvv_match: bool = False
    shipping_address: str = ""
    courier_name: str = ""
    tracking_number: str = ""
    delivery_status: str = "pending"
    delivered_at: Optional[datetime] = None
    delivery_proof: Dict[str, Any] = Field(default_factory=dict)
    post_purchase_logs: List[Dict[str, Any]] = Field(default_factory=list)


class OrderRead(BaseModel):
    order_id: str
    gateway_id: str
    customer_id: str
    customer_name: str
    customer_email: str
    amount: float
    currency: str
    product_name: str
    product_type: str
    checkout_ip: str
    checkout_location: str
    device_fingerprint: str
    historical_ips: List[str]
    historical_devices: List[str]
    otp_verified: bool
    three_ds_status: str
    avs_result: str
    cvv_match: bool
    shipping_address: str
    courier_name: str
    tracking_number: str
    delivery_status: str
    delivered_at: Optional[datetime]
    delivery_proof: Dict[str, Any]
    post_purchase_logs: List[Dict[str, Any]]
    purchased_at: datetime

    model_config = {"from_attributes": True}
