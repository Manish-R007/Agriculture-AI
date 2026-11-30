"""
AgriConnect AI - Payment, Wallet & Transaction Schemas
"""

from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field


class RazorpayOrderCreateRequest(BaseModel):
    purpose: Literal["transaction", "wallet_topup"]
    transaction_id: Optional[str] = None
    amount_inr: Optional[float] = Field(None, gt=0, le=500000)


class RazorpayOrderResponse(BaseModel):
    order_id: str
    amount_paise: int
    amount_inr: float
    currency: str = "INR"
    key_id: str
    purpose: str
    transaction_id: Optional[str] = None


class RazorpayVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    purpose: Literal["transaction", "wallet_topup"]
    transaction_id: Optional[str] = None


class TransactionResponse(BaseModel):
    id: str
    product_id: str
    bid_id: str
    farmer_id: str
    buyer_id: str
    crop_name: str
    quantity: float
    unit: str
    amount: float
    status: str
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    payment_method: Optional[str] = None
    reward_points_earned: int
    created_at: datetime
    completed_at: Optional[datetime] = None


class WalletResponse(BaseModel):
    id: str
    user_id: str
    balance: float
    currency: str
    is_active: bool
    updated_at: datetime


class WalletTransactionResponse(BaseModel):
    id: str
    wallet_id: str
    user_id: str
    type: str
    amount: float
    description: str
    reference_id: Optional[str] = None
    balance_after: float
    status: str
    created_at: datetime
