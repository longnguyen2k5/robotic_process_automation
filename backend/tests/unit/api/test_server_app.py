from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from backend.app.server import create_app


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "rpa-backend"


def test_readiness_check(client):
    response = client.get("/ready")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database_connected" in data


def test_openapi_docs(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert data["info"]["title"] == "RPA Automation & Orchestration Platform API"
    assert "/api/v1/plans/dispatch" in data["paths"]
    assert "/api/v1/executions" in data["paths"]
    assert "/api/v1/gitops/branches" in data["paths"]
    assert "/api/v1/compiler/blueprints" in data["paths"]
