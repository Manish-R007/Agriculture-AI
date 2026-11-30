"""
AgriConnect AI - Product (Crop Listing) Document Model
"""

from datetime import datetime, timezone
from typing import Optional, List
from beanie import Document, Indexed, Link
from pydantic import Field
from bson import ObjectId


class Product(Document):
    """Agricultural product listing by a farmer."""

    farmer_id: Indexed(str) = Field(...)
    farmer_name: str = Field(...)
    crop_name: Indexed(str) = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(default="crops")  # crops, fruits, vegetables, grains, spices, etc.
    quantity: float = Field(..., gt=0)
    unit: str = Field(default="kg")  # kg, quintal, ton, pieces, dozen
    expected_price: float = Field(..., gt=0)
    quality: str = Field(default="standard")  # premium, standard, economy
    harvest_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    images: List[str] = Field(default_factory=list)  # List of image file paths

    # Location
    location: Optional[str] = None
    location_coords: Optional[dict] = None  # {"lat": float, "lng": float}
    district: Optional[str] = None
    state: Optional[str] = Field(default="Karnataka")

    # Bidding status
    status: Indexed(str) = Field(default="active")  # active, bidding, sold, expired, cancelled
    highest_bid: float = Field(default=0.0)
    total_bids: int = Field(default=0)
    accepted_bid_id: Optional[str] = None
    winning_buyer_id: Optional[str] = None

    # Timestamps
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "products"
        indexes = [
            "farmer_id",
            "crop_name",
            "status",
            "category",
            "created_at",
        ]
