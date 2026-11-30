"""
AgriConnect AI - Wallet Document Models
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class Wallet(Document):
    """Buyer wallet for managing funds."""

    user_id: Indexed(str, unique=True) = Field(...)
    balance: float = Field(default=0.0, ge=0)
    currency: str = Field(default="INR")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "wallets"
        indexes = ["user_id"]


class WalletTransaction(Document):
    """Individual wallet transaction record."""

    wallet_id: Indexed(str) = Field(...)
    user_id: Indexed(str) = Field(...)
    type: str = Field(...)  # credit, debit
    amount: float = Field(..., gt=0)
    description: str = Field(...)
    reference_id: Optional[str] = None  # razorpay_payment_id or transaction_id
    balance_after: float = Field(...)
    status: str = Field(default="completed")  # completed, pending, failed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "wallet_transactions"
        indexes = [
            "wallet_id",
            "user_id",
            "created_at",
        ]
