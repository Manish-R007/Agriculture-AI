"""
AgriConnect AI - Chat Message Document Model
"""

from datetime import datetime, timezone
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field


class ChatMessage(Document):
    """Real-time chat message between users."""

    sender_id: Indexed(str) = Field(...)
    receiver_id: Indexed(str) = Field(...)
    message: str = Field(..., min_length=1, max_length=5000)
    message_type: str = Field(default="text")  # text, image, system
    is_read: bool = Field(default=False)
    product_id: Optional[str] = None  # optional link to a product listing
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "chat_messages"
        indexes = [
            "sender_id",
            "receiver_id",
            [("sender_id", 1), ("receiver_id", 1), ("created_at", -1)],
        ]
