from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from fastapi import FastAPI
from backend.app.api.v1.api_router import api_v1_router
from backend.app.infrastructure.database.models import PlanRunModel
from backend.app.infrastructure.database.session import get_db


@pytest.fixture
def client(db_session: Session):
    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    test_app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(test_app) as test_client:
        yield test_client


def test_dispatch_plan_api_endpoint(client, db_session: Session):
    with patch(
        "backend.app.domains.dispatcher.infrastructure.temporal_workflow_dispatcher.get_temporal_client"
    ) as mock_get_temporal:
        mock_client = AsyncMock()
        mock_handle = AsyncMock()
        mock_handle.id = "wf_bp_pizza_test_9999"
        mock_client.start_workflow.return_value = mock_handle
        mock_get_temporal.return_value = mock_client

        payload = {
            "blueprint_id": "blueprints/pizza.yaml",
            "run_name": "Test Pizza Dispatch",
            "inputs": {
                "customer_name": "Antigravity User",
                "quantity": 3,
            },
        }

        response = client.post("/api/v1/plans/dispatch", json=payload)

        assert response.status_code == 202
        data = response.json()
        assert data["workflow_id"].startswith("wf_bp_")
        assert data["blueprint_id"] == "blueprints/pizza.yaml"
        assert data["run_name"] == "Test Pizza Dispatch"
        assert data["status"] == "RUNNING"
        assert "dispatched_at" in data

        # Kiểm tra trạng thái đã được lưu vào database
        wf_id = data["workflow_id"]
        saved_run = (
            db_session.query(PlanRunModel)
            .filter(PlanRunModel.workflow_id == wf_id)
            .first()
        )
        assert saved_run is not None
        assert saved_run.status == "RUNNING"
        assert saved_run.blueprint_id == "blueprints/pizza.yaml"
        assert saved_run.inputs["customer_name"] == "Antigravity User"
