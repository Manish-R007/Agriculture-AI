"""
AgriConnect AI - Common Pydantic Schemas
Shared response models across API routes.
"""

from typing import Generic, TypeVar, Optional, List, Any
from pydantic import BaseModel, Field

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""

    success: bool = True
    message: str = "OK"
    data: Optional[T] = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated list response."""

    items: List[T]
    total: int
    page: int
    limit: int
    pages: int


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    app: str
    database: str
    mongodb_connected: bool
    collections: List[str] = Field(default_factory=list)
