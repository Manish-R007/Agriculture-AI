"""
AgriConnect AI - Reward Points Document Models
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class RewardPoints(Document):
    """Farmer's total reward points and level."""

    user_id: Indexed(str, unique=True) = Field(...)
    total_points: int = Field(default=0, ge=0)
    current_level: str = Field(default="Bronze")  # Bronze, Silver, Gold, Platinum
    transactions_count: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def next_level(self) -> str:
        levels = {"Bronze": "Silver", "Silver": "Gold", "Gold": "Platinum", "Platinum": "Platinum"}
        return levels.get(self.current_level, "Bronze")

    @property
    def points_to_next_level(self) -> int:
        thresholds = {"Bronze": 500, "Silver": 2000, "Gold": 5000, "Platinum": float("inf")}
        threshold = thresholds.get(self.current_level, 500)
        return max(0, int(threshold) - self.total_points) if threshold != float("inf") else 0

    class Settings:
        name = "reward_points"
        indexes = ["user_id"]


class RewardHistory(Document):
    """Individual reward point transaction."""

    user_id: Indexed(str) = Field(...)
    transaction_id: Optional[str] = None
    points: int = Field(...)
    type: str = Field(...)  # earned, redeemed
    description: str = Field(...)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "reward_history"
        indexes = ["user_id", "created_at"]
