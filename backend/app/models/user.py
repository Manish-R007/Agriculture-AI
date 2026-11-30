"""
AgriConnect AI - User Document Model
"""

from datetime import datetime, timezone
from typing import Optional, List
from beanie import Document, Indexed
from pydantic import Field, EmailStr


class User(Document):
    """User document for farmers, buyers, and admins."""

    full_name: str = Field(..., min_length=2, max_length=100)
    email: Indexed(str, unique=True) = Field(...)
    phone: Optional[str] = Field(None, max_length=15)
    password_hash: str = Field(...)
    role: Indexed(str) = Field(..., pattern="^(farmer|buyer|admin)$")
    is_active: bool = Field(default=True)
    is_verified: bool = Field(default=False)
    preferred_language: str = Field(default="en")
    profile_image: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Farmer-specific fields
    farm_address: Optional[str] = None
    farm_location: Optional[dict] = None  # {"lat": float, "lng": float}
    farm_size: Optional[str] = None
    crops_grown: Optional[List[str]] = Field(default_factory=list)
    farming_experience_years: Optional[int] = None
    district: Optional[str] = None
    state: Optional[str] = Field(default="Karnataka")

    # Buyer-specific fields
    business_name: Optional[str] = None
    business_type: Optional[str] = None  # wholesaler, retailer, consumer, company
    business_address: Optional[str] = None
    gst_number: Optional[str] = None

    class Settings:
        name = "users"
        indexes = [
            "email",
            "role",
            "is_active",
        ]

    class Config:
        json_schema_extra = {
            "example": {
                "full_name": "Ramesh Kumar",
                "email": "ramesh@example.com",
                "phone": "9876543210",
                "role": "farmer",
                "preferred_language": "kn",
            }
        }
