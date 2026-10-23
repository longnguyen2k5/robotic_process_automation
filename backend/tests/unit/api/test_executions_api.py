from __future__ import annotations

from unittest.mock import AsyncMock, patch
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.api.dependencies.database import get_db
from backend.app.api.v1.api_router import api_v1_router
from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    SyncWorkflowResultDTO,
)
from backend.app.infrastructure.database.models import (
    ActionResultModel,
    PlanRunModel,
    StepIterationResultModel,
    StepResultModel,
    WorkflowQuerySnapshotModel,
)


@pytest.fixture
def client(db_session: Session):
    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    test_app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(test_app) as test_client:
        yield test_client


def test_list_executions_empty(client):
    response = client.get("/api/v1/executions")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["items"] == []


def test_list_and_get_execution_detail(client, db_session: Session):
    # Tạo sample execution tree trong SQLite
    run = PlanRunModel(
        workflow_id="wf_test_123",
        blueprint_id="blueprints/order.yaml",
        run_name="Order Test Run",
        status="SUCCESS",
        total_duration_ms=1200.5,
    )
    db_session.add(run)
    db_session.flush()

    action = ActionResultModel(
        plan_run_id=run.id,
        action_name="Login Step",
        action_id="actions/login.yaml",
        execution_order=1,
        status="SUCCESS",
        duration_ms=400.0,
    )
    db_session.add(action)
    db_session.flush()

    step = StepResultModel(
        action_result_id=action.id,
        step_order=1,
        step_id="steps/fill_user.json",
        status="SUCCESS",
        duration_ms=200.0,
    )
    db_session.add(step)
    db_session.flush()

    iteration = StepIterationResultModel(
        step_result_id=step.id,
        loop_index=0,
        loop_item_repr="default",
        status="SUCCESS",
        duration_ms=200.0,
    )
    db_session.add(iteration)

    snapshot = WorkflowQuerySnapshotModel(
        workflow_id="wf_test_123",
        plan_run_id=run.id,
        query_type="get_progress",
        status="RUNNING",
        progress_percent=50.0,
    )
    db_session.add(snapshot)
    db_session.commit()

    # 1. Test List Executions
    list_resp = client.get("/api/v1/executions?status=SUCCESS")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["items"][0]["workflow_id"] == "wf_test_123"

    # 2. Test Get Run Detail by ID
    detail_resp = client.get(f"/api/v1/executions/{run.id}")
    assert detail_resp.status_code == 200
    detail_data = detail_resp.json()
    assert detail_data["workflow_id"] == "wf_test_123"
    assert len(detail_data["action_results"]) == 1
    assert detail_data["action_results"][0]["action_name"] == "Login Step"
    assert len(detail_data["action_results"][0]["step_results"]) == 1
    assert len(detail_data["action_results"][0]["step_results"][0]["iterations"]) == 1

    # 3. Test Get Run by Workflow ID
    wf_resp = client.get("/api/v1/executions/by-workflow/wf_test_123")
    assert wf_resp.status_code == 200
    assert wf_resp.json()["id"] == run.id

    # 4. Test Get Snapshots
    snap_resp = client.get("/api/v1/executions/wf_test_123/snapshots")
    assert snap_resp.status_code == 200
    snap_data = snap_resp.json()
    assert len(snap_data) == 1
    assert snap_data[0]["progress_percent"] == 50.0


def test_get_execution_detail_not_found(client):
    response = client.get("/api/v1/executions/non_existent_id")
    assert response.status_code == 404


def test_sync_workflow_execution(client):
    with patch(
        "backend.app.domains.execution_history.application.services.execution_history_sync_service.ExecutionHistorySyncService.sync_workflow_execution",
        new_callable=AsyncMock,
    ) as mock_sync:
        mock_sync.return_value = SyncWorkflowResultDTO(
            success=True,
            workflow_id="wf_sync_999",
            status="SUCCESS",
            plan_run_id="run_123",
            synced_actions_count=3,
        )

        response = client.post("/api/v1/executions/wf_sync_999/sync")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["workflow_id"] == "wf_sync_999"
        assert data["synced_actions_count"] == 3


def test_get_execution_detail_smart_by_workflow_id(client, db_session: Session):
    run = PlanRunModel(
        workflow_id="wf_smart_lookup_777",
        blueprint_id="blueprints/lookup.yaml",
        run_name="Lookup Test",
        status="RUNNING",
    )
    db_session.add(run)
    db_session.flush()

    # Truy vấn trực tiếp bằng workflow_id qua endpoint /{id}
    response = client.get("/api/v1/executions/wf_smart_lookup_777")
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_id"] == "wf_smart_lookup_777"
    assert data["blueprint_id"] == "blueprints/lookup.yaml"


def test_dispatch_execution_adhoc(client):
    with patch(
        "backend.app.domains.dispatcher.infrastructure.temporal_workflow_dispatcher.TemporalWorkflowDispatcher.dispatch",
        new_callable=AsyncMock,
    ) as mock_dispatch:
        mock_dispatch.return_value = "wf_dispatched_adhoc_123"

        response = client.post(
            "/api/v1/executions/dispatch",
            json={
                "blueprint_id": "blueprints/adhoc.yaml",
                "inputs": {"user": "tester"},
                "dry_run": True,
            },
        )
        assert response.status_code == 202
        data = response.json()
        assert data["total"] == 1
        assert data["successful_count"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["workflow_id"] == "wf_dispatched_adhoc_123"
        assert data["items"][0]["dry_run"] is True

