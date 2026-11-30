"""
AgriConnect AI - Admin-Configurable Reward Rule Document Model
"""

from datetime import datetime, timezone
from beanie import Document
from pydantic import Field


class RewardRule(Document):
    """Configurable reward rules managed by administrators."""

    rule_key: str = Field(default="default", unique=True)
    points_per_100_inr: int = Field(default=5, ge=0)
    first_listing_bonus: int = Field(default=25, ge=0)
    profile_completion_bonus: int = Field(default=50, ge=0)
    silver_threshold: int = Field(default=500, ge=1)
    gold_threshold: int = Field(default=2000, ge=1)
    platinum_threshold: int = Field(default=5000, ge=1)
    discount_per_100_points_inr: float = Field(default=50.0, ge=0)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "reward_rules"
