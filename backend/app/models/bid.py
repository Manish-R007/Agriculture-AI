"""
AgriConnect AI - Bid Document Model
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class Bid(Document):
    """Bid placed by a buyer on a product."""

    product_id: Indexed(str) = Field(...)
    buyer_id: Indexed(str) = Field(...)
    buyer_name: str = Field(...)
    farmer_id: str = Field(...)
    amount: float = Field(..., gt=0)
    message: Optional[str] = Field(None, max_length=500)
    status: Indexed(str) = Field(default="pending")  # pending, accepted, rejected, outbid, cancelled
    is_highest: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "bids"
        indexes = [
            "product_id",
            "buyer_id",
            "farmer_id",
            "status",
            [("product_id", 1), ("amount", -1)],  # Compound index for highest bid lookup
        ]
