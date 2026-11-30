"""
AgriConnect AI - AI Conversation Document Model
"""

from datetime import datetime, timezone
from typing import List, Optional
from beanie import Document, Indexed
from pydantic import Field


class AIConversation(Document):
    """AI chatbot conversation history."""

    user_id: Indexed(str) = Field(...)
    title: Optional[str] = Field(default="New Conversation")
    messages: List[dict] = Field(default_factory=list)
    # Each message: {"role": "user"|"assistant", "content": str, "timestamp": str}
    language: str = Field(default="en")
    is_voice: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "ai_conversations"
        indexes = [
            "user_id",
            "created_at",
        ]
