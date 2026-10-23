from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
)
from backend.app.domains.execution_history.application.dtos.workflow_query_dtos import (
    WorkflowProgressDTO,
)
from backend.app.domains.execution_history.application.services.execution_history_query_service import (
    ExecutionHistoryQueryService,
)
from backend.app.domains.execution_history.application.services.execution_history_sync_service import (
    ExecutionHistorySyncService,
)
from backend.app.domains.execution_history.application.services.temporal_execution_fetcher import (
    TemporalExecutionFetcherService,
)
from backend.app.domains.execution_history.infrastructure.repositories.execution_history_repository import (
    ExecutionHistoryRepository,
)
from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)
from backend.app.domains.runner.application.dtos.plan_result_dto import (
    PlanResultDTO,
)
from backend.app.infrastructure.database.base_model import Base
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from temporalio.client import WorkflowExecutionDescription, WorkflowExecutionStatus


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.mark.asyncio
async def test_sync_progress_snapshot(db_session: Session):
    """Kiểm tra đồng bộ snapshot tiến độ khi workflow đang chạy"""
    repo = ExecutionHistoryRepository(db_session)
    mock_fetcher = MagicMock(spec=TemporalExecutionFetcherService)

    progress_data = WorkflowProgressDTO(
        workflow_id="wf_live_01",
        blueprint_id="blueprints/sample.yaml",
        phase="PROCESS",
        status="RUNNING",
        current_node_name="action_login",
        completed_nodes_count=1,
        total_nodes_count=3,
        progress_percent=33.33,
        elapsed_duration_ms=500.0,
    )
    mock_fetcher.query_progress = AsyncMock(return_value=progress_data)

    sync_service = ExecutionHistorySyncService(fetcher=mock_fetcher, repository=repo)

    snapshot = await sync_service.sync_progress_snapshot("wf_live_01")
    assert snapshot.id is not None
    assert snapshot.workflow_id == "wf_live_01"
    assert snapshot.status == "RUNNING"
    assert snapshot.progress_percent == 33.33
    assert snapshot.current_node_name == "action_login"


@pytest.mark.asyncio
async def test_sync_final_execution(db_session: Session):
    """Kiểm tra đồng bộ toàn bộ kết quả khi workflow hoàn tất"""
    repo = ExecutionHistoryRepository(db_session)
    mock_fetcher = MagicMock(spec=TemporalExecutionFetcherService)

    act = ActionResultDTO(
        action_name="node_1",
        action_id="actions/a.yaml",
        status="SUCCESS",
        duration_ms=100.0,
    )
    final_plan_result = PlanResultDTO(
        blueprint_id="blueprints/main.yaml",
        workflow_id="wf_done_01",
        status="SUCCESS",
        total_duration_ms=250.0,
        final_context={"outputs": {}},
        action_results=[act],
    )
    mock_fetcher.fetch_final_result = AsyncMock(return_value=final_plan_result)

    sync_service = ExecutionHistorySyncService(fetcher=mock_fetcher, repository=repo)

    saved_run = await sync_service.sync_final_execution(
        workflow_id="wf_done_01",
        run_name="Completed Run",
        triggered_by="operator",
    )

    assert saved_run.id is not None
    assert saved_run.workflow_id == "wf_done_01"
    assert saved_run.status == "SUCCESS"
    assert len(saved_run.action_results) == 1
    assert saved_run.action_results[0].action_name == "node_1"


@pytest.mark.asyncio
async def test_sync_workflow_auto_routing(db_session: Session):
    """Kiểm tra auto routing: RUNNING -> snapshot, COMPLETED -> full result"""
    repo = ExecutionHistoryRepository(db_session)
    mock_fetcher = MagicMock(spec=TemporalExecutionFetcherService)

    # 1. Trạng thái RUNNING
    desc_running = MagicMock(spec=WorkflowExecutionDescription)
    desc_running.status = WorkflowExecutionStatus.RUNNING
    mock_fetcher.fetch_workflow_description = AsyncMock(return_value=desc_running)

    mock_fetcher.query_progress = AsyncMock(
        return_value=WorkflowProgressDTO(
            workflow_id="wf_auto_1",
            blueprint_id="bp1",
            phase="PROCESS",
            status="RUNNING",
            progress_percent=50.0,
        )
    )

    sync_service = ExecutionHistorySyncService(fetcher=mock_fetcher, repository=repo)

    res_running = await sync_service.sync_workflow_auto("wf_auto_1")
    assert res_running.success is True
    assert res_running.is_live_snapshot is True
    assert res_running.status == "RUNNING"

    # 2. Trạng thái COMPLETED
    desc_completed = MagicMock(spec=WorkflowExecutionDescription)
    desc_completed.status = WorkflowExecutionStatus.COMPLETED
    mock_fetcher.fetch_workflow_description = AsyncMock(return_value=desc_completed)

    mock_fetcher.fetch_final_result = AsyncMock(
        return_value=PlanResultDTO(
            blueprint_id="bp1",
            workflow_id="wf_auto_1",
            status="SUCCESS",
            total_duration_ms=100.0,
            action_results=[],
        )
    )

    res_completed = await sync_service.sync_workflow_auto("wf_auto_1")
    assert res_completed.success is True
    assert res_completed.is_live_snapshot is False
    assert res_completed.status == "SUCCESS"

    # 3. Trạng thái FAILED (Temporal raise WorkflowFailureError / fetch_final_result throws)
    desc_failed = MagicMock(spec=WorkflowExecutionDescription)
    desc_failed.status = WorkflowExecutionStatus.FAILED
    desc_failed.start_time = None
    desc_failed.close_time = None
    mock_fetcher.fetch_workflow_description = AsyncMock(return_value=desc_failed)
    mock_fetcher.fetch_final_result = AsyncMock(side_effect=Exception("Activity compilation failed"))
    mock_fetcher.query_runtime_state = AsyncMock(side_effect=Exception("Workflow closed"))

    res_failed = await sync_service.sync_workflow_auto("wf_failed_1")
    assert res_failed.success is True
    assert res_failed.is_live_snapshot is False
    assert res_failed.status == "FAILED"
    assert repo.get_by_workflow_id("wf_failed_1").status == "FAILED"


def test_query_service(db_session: Session):
    """Kiểm tra ExecutionHistoryQueryService đọc từ database"""
    repo = ExecutionHistoryRepository(db_session)
    query_service = ExecutionHistoryQueryService(repository=repo)

    # Ghi dữ liệu mẫu
    from backend.app.infrastructure.database.models import PlanRunModel

    run = PlanRunModel(
        workflow_id="wf_query_01",
        blueprint_id="blueprints/q.yaml",
        run_name="Query Run",
        status="SUCCESS",
    )
    repo.save_plan_run(run)

    # Đọc chi tiết bằng ID
    detail = query_service.get_run_detail(run.id)
    assert detail is not None
    assert detail.workflow_id == "wf_query_01"

    # Đọc bằng workflow_id
    by_wf = query_service.get_run_by_workflow_id("wf_query_01")
    assert by_wf is not None
    assert by_wf.run_name == "Query Run"

    # List runs phân trang
    paged = query_service.list_runs(ExecutionHistoryFilterDTO(limit=10, offset=0))
    assert paged["total"] == 1
    assert paged["page"] == 1
    assert len(paged["items"]) == 1
