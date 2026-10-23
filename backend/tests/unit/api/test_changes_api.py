from unittest.mock import AsyncMock, patch
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.api.v1.api_router import api_v1_router
from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchResultDTO,
)
from backend.app.infrastructure.database.models import ChangeModel
from backend.app.infrastructure.database.session import get_db


@pytest.fixture
def client(db_session: Session):
    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    test_app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(test_app) as test_client:
        yield test_client


def test_create_and_list_changes_api(client, db_session: Session):
    # 1. Create Change
    payload = {
        "name": "Kịch bản Thu Thập Giá",
        "blueprint_id": "blueprints/crawl_prices.yaml",
        "inputs": {"category": "electronics", "pages": 5},
        "description": "Thu thập giá thiết bị điện tử",
        "tags": ["daily", "crawl"],
    }
    create_res = client.post("/api/v1/changes", json=payload)
    assert create_res.status_code == 201
    created_data = create_res.json()
    assert created_data["id"] is not None
    assert created_data["name"] == "Kịch bản Thu Thập Giá"
    assert created_data["inputs"]["category"] == "electronics"

    change_id = created_data["id"]

    # 2. Get Change Detail
    get_res = client.get(f"/api/v1/changes/{change_id}")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Kịch bản Thu Thập Giá"

    # 3. List Changes
    list_res = client.get("/api/v1/changes?search=Thu+Thập")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] == 1
    assert len(list_data["items"]) == 1

    # 4. Update Change
    update_res = client.put(
        f"/api/v1/changes/{change_id}",
        json={"name": "Kịch bản Thu Thập Giá (Đã Sửa)", "inputs": {"category": "books"}},
    )
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Kịch bản Thu Thập Giá (Đã Sửa)"
    assert update_res.json()["inputs"]["category"] == "books"

    # 5. Delete Change
    del_res = client.delete(f"/api/v1/changes/{change_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/changes/{change_id}").status_code == 404


def test_batch_dispatch_changes_api(client, db_session: Session):
    # Tạo 2 changes trong DB
    c1 = ChangeModel(
        name="Task Alpha",
        blueprint_id="blueprints/alpha.yaml",
        inputs={"target": "A"},
    )
    c2 = ChangeModel(
        name="Task Beta",
        blueprint_id="blueprints/beta.yaml",
        inputs={"target": "B"},
    )
    db_session.add_all([c1, c2])
    db_session.commit()

    with patch(
        "backend.app.domains.dispatcher.infrastructure.temporal_workflow_dispatcher.get_temporal_client"
    ) as mock_get_temporal:
        mock_client = AsyncMock()
        mock_handle = AsyncMock()
        mock_handle.id = "wf_batch_test_123"
        mock_client.start_workflow.return_value = mock_handle
        mock_get_temporal.return_value = mock_client

        payload = {
            "change_ids": [c1.id, c2.id],
            "triggered_by": "tester",
        }
        dispatch_res = client.post("/api/v1/changes/dispatch", json=payload)
        assert dispatch_res.status_code == 202
        data = dispatch_res.json()
        assert data["total"] == 2
        assert data["successful_count"] == 2
        assert len(data["items"]) == 2
        assert data["items"][0]["status"] == "DISPATCHED"
        assert data["items"][1]["status"] == "DISPATCHED"
