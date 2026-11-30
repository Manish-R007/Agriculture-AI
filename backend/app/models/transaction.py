"""
AgriConnect AI - Transaction Document Model
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class Transaction(Document):
    """Record of a completed transaction between farmer and buyer."""

    product_id: Indexed(str) = Field(...)
    bid_id: str = Field(...)
    farmer_id: Indexed(str) = Field(...)
    buyer_id: Indexed(str) = Field(...)
    crop_name: str = Field(...)
    quantity: float = Field(..., gt=0)
    unit: str = Field(...)
    amount: float = Field(..., gt=0)
    status: Indexed(str) = Field(default="pending")  # pending, payment_initiated, completed, failed, refunded
    
    # Razorpay payment details
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    razorpay_signature: Optional[str] = None
    payment_method: Optional[str] = None  # card, upi, netbanking, wallet

    # Reward points awarded to farmer
    reward_points_earned: int = Field(default=0)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

    class Settings:
        name = "transactions"
        indexes = [
            "product_id",
            "farmer_id",
            "buyer_id",
            "status",
            "razorpay_order_id",
        ]
