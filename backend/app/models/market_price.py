"""
AgriConnect AI - Market Price Document Model
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class MarketPrice(Document):
    """Agricultural market price data from external sources."""

    crop_name: Indexed(str) = Field(...)
    market_name: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = Field(default="Karnataka")
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None  # most common transaction price
    unit: str = Field(default="quintal")
    source: str = Field(...)  # agmarknet, data.gov.in, manual
    source_url: Optional[str] = None
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    price_date: Optional[datetime] = None  # date the price was recorded at source

    class Settings:
        name = "market_prices"
        indexes = [
            "crop_name",
            "state",
            "district",
            "fetched_at",
            [("crop_name", 1), ("fetched_at", -1)],
        ]
