"""
AgriConnect AI - Bid Pydantic Schemas
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class BidPlaceRequest(BaseModel):
    product_id: str
    amount: float = Field(..., gt=0)
    message: Optional[str] = Field(None, max_length=500)


class BidResponse(BaseModel):
    id: str
    product_id: str
    buyer_id: str
    buyer_name: str
    farmer_id: str
    amount: float
    message: Optional[str] = None
    status: str
    is_highest: bool
    created_at: datetime
    updated_at: datetime
    # Optional enriched fields for buyer/farmer views
    crop_name: Optional[str] = None
    product_status: Optional[str] = None
    transaction_id: Optional[str] = None
    transaction_status: Optional[str] = None


class ProductBidsSummaryResponse(BaseModel):
    product_id: str
    highest_bid: float
    expected_price: float
    total_bids: int
    unique_buyers_count: int
    product_status: str
    bids: List[BidResponse]
