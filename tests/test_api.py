import sys
from pathlib import Path

import pytest

try:
    import crewai
    CREWAI_AVAILABLE = True
except ImportError:
    CREWAI_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not CREWAI_AVAILABLE,
    reason="crewai no instalado — omitiendo tests de API",
)

if CREWAI_AVAILABLE:
    from httpx import ASGITransport, AsyncClient
    from src.main import app
else:
    app = None


@pytest.fixture
async def client():
    if app is None:
        pytest.skip("crewai no instalado")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "total_analyses" in data


@pytest.mark.asyncio
async def test_analyze_endpoint(client):
    payload = {"text": "Texto de prueba para analizar desinformación y propaganda política"}
    resp = await client.post("/analyze", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completo"
    assert "id" in data
    assert "resumen" in data


@pytest.mark.asyncio
async def test_analyze_fast_endpoint(client):
    payload = {"text": "Prueba rápida de análisis cognitivo"}
    resp = await client.post("/analyze/fast", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "ataque_detectado" in data
    assert "nivel_sofisticacion" in data


@pytest.mark.asyncio
async def test_analyze_endpoint_invalid_text(client):
    resp = await client.post("/analyze", json={"text": "corto"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_analyze_batch_endpoint(client):
    payload = {
        "texts": [
            "Primer texto de análisis de desinformación",
            "Segundo texto sobre propaganda política",
        ]
    }
    resp = await client.post("/analyze/batch", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["status"] == "completo"


@pytest.mark.asyncio
async def test_history_endpoint(client):
    resp = await client.get("/history?limit=5")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_stats_endpoint(client):
    resp = await client.get("/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_analisis" in data


@pytest.mark.asyncio
async def test_report_not_found(client):
    resp = await client.get("/report/no-existe")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_report_markdown_not_found(client):
    resp = await client.get("/report/markdown/no-existe")
    assert resp.status_code == 404
