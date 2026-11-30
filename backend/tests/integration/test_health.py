"""
AgriConnect AI - Phase 2 Integration Tests
Verifies FastAPI startup, MongoDB connectivity, and health endpoints.
"""

import pytest
from httpx import AsyncClient, ASGITransport
from asgi_lifespan import LifespanManager
from app.main import app


@pytest.mark.asyncio
async def test_root_endpoint():
    async with LifespanManager(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["app"] == "AgriConnect AI"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_health_endpoint_mongodb():
    async with LifespanManager(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["mongodb_connected"] is True
    assert data["database"] == "agriconnect_ai"
