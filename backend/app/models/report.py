"""
AgriConnect AI - Report Document Model (for Admin Moderation)
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class Report(Document):
    """User or listing moderation report."""

    reporter_id: Indexed(str) = Field(...)
    reporter_name: str = Field(...)
    target_type: str = Field(..., pattern="^(listing|user|equipment)$")
    target_id: Indexed(str) = Field(...)
    reason: str = Field(..., min_length=3, max_length=1000)
    status: Indexed(str) = Field(default="open")  # open, resolved, dismissed
    admin_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None

    class Settings:
        name = "reports"
        indexes = ["status", "target_id", "reporter_id"]
