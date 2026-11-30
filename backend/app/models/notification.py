"""
AgriConnect AI - Notification Document Model
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class Notification(Document):
    """Real-time notification for users."""

    user_id: Indexed(str) = Field(...)
    title: str = Field(..., max_length=200)
    message: str = Field(..., max_length=1000)
    type: str = Field(...)  # bid_received, bid_accepted, bid_rejected, bid_outbid,
                             # payment_received, payment_completed, transaction_completed,
                             # wallet_credited, reward_earned, system
    reference_id: Optional[str] = None  # ID of related entity (product, bid, transaction)
    reference_type: Optional[str] = None  # product, bid, transaction, wallet
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "notifications"
        indexes = [
            "user_id",
            [("user_id", 1), ("is_read", 1), ("created_at", -1)],
        ]
