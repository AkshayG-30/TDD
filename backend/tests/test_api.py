"""Integration test for the full API pipeline."""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "llm_provider" in data


@pytest.mark.asyncio
async def test_root_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Temporal Knowledge Drift Detector"


@pytest.mark.asyncio
async def test_analyze_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/analyze",
            json={"question": "What is the latest version of FastAPI?"},
        )
    assert response.status_code == 200
    data = response.json()

    # Check top-level structure
    assert data["query"] == "What is the latest version of FastAPI?"
    assert "generated_answer" in data
    assert "claims" in data
    assert "overall" in data
    assert "final_answer" in data
    assert "warnings" in data
    assert "sources" in data
    assert "metadata" in data

    # Check claims structure
    assert len(data["claims"]) > 0
    for claim in data["claims"]:
        assert "claim_id" in claim
        assert "text" in claim
        assert "claim_type" in claim

    # Check overall structure
    assert "answer_confidence" in data["overall"]
    assert "knowledge_freshness" in data["overall"]
    assert "temporal_risk" in data["overall"]

    # Check metadata
    assert "model_used" in data["metadata"]
    assert "pipeline_duration_ms" in data["metadata"]


@pytest.mark.asyncio
async def test_analyze_empty_question():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/analyze",
            json={"question": ""},
        )
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_analyze_python_question():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/analyze",
            json={"question": "What is the latest version of Python?"},
        )
    assert response.status_code == 200
    data = response.json()
    assert len(data["claims"]) > 0
    assert data["overall"]["temporal_risk"] in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
