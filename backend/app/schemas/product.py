"""
AgriConnect AI - Product (Crop Listing) Pydantic Schemas
"""

from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, Field


class ProductCreateRequest(BaseModel):
    crop_name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    category: str = Field(default="crops", max_length=50)
    quantity: float = Field(..., gt=0)
    unit: Literal["kg", "quintal", "ton", "pieces", "dozen"] = "kg"
    expected_price: float = Field(..., gt=0)
    quality: Literal["premium", "standard", "economy"] = "standard"
    harvest_date: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=250)
    location_coords: Optional[dict] = None  # {"lat": float, "lng": float}
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(default="Karnataka", max_length=100)


class ProductUpdateRequest(BaseModel):
    crop_name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(None, max_length=50)
    quantity: Optional[float] = Field(None, gt=0)
    unit: Optional[Literal["kg", "quintal", "ton", "pieces", "dozen"]] = None
    expected_price: Optional[float] = Field(None, gt=0)
    quality: Optional[Literal["premium", "standard", "economy"]] = None
    harvest_date: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=250)
    location_coords: Optional[dict] = None
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    status: Optional[Literal["active", "cancelled"]] = None


class ProductResponse(BaseModel):
    id: str
    farmer_id: str
    farmer_name: str
    crop_name: str
    description: Optional[str] = None
    category: str
    quantity: float
    unit: str
    expected_price: float
    quality: str
    harvest_date: Optional[datetime] = None
    images: List[str] = Field(default_factory=list)
    location: Optional[str] = None
    location_coords: Optional[dict] = None
    district: Optional[str] = None
    state: Optional[str] = None
    status: str
    highest_bid: float
    total_bids: int
    accepted_bid_id: Optional[str] = None
    winning_buyer_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
