"""Module 9 FastAPI smoke tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dfai.api.main import app

client = TestClient(app)
_HAS_ARTIFACTS = (Path("synthetic_data/v0.3/recommend/recommendations.parquet").exists()
                  and Path("synthetic_data/v0.3/forecasting/predictions.parquet").exists())


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.skipif(not _HAS_ARTIFACTS, reason="requires generated forecast/recommend artifacts")
def test_recommendations_endpoint():
    r = client.get("/recommendations?limit=5")
    assert r.status_code == 200
    body = r.json()
    assert len(body) <= 5
    assert all("action" in row and "rupee_impact" in row for row in body)


@pytest.mark.skipif(not _HAS_ARTIFACTS, reason="requires generated forecast/recommend artifacts")
def test_kpis_endpoint():
    r = client.get("/kpis")
    assert r.status_code == 200
    assert "forecast" in r.json() and "inventory" in r.json()
