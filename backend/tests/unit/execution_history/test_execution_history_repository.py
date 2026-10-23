from __future__ import annotations

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
)
from backend.app.domains.execution_history.infrastructure.repositories.execution_history_repository import (
    ExecutionHistoryRepository,
)
from backend.app.infrastructure.database.base_model import Base
from backend.app.infrastructure.database.models import (
    ActionResultModel,
    PlanRunModel,
    StepResultModel,
    WorkflowQuerySnapshotModel,
)
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def db_session():
    """Tạo database SQLite trong RAM để phục vụ test độc lập"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


def test_repository_save_and_get_plan_run(db_session: Session):
    repo = ExecutionHistoryRepository(db_session)

    plan_run = PlanRunModel(
        workflow_id="wf_repo_01",
        blueprint_id="blueprints/login.yaml",
        run_name="Run Login",
        status="RUNNING",
    )
    act = ActionResultModel(
        action_name="login",
        action_id="actions/login.yaml",
        status="SUCCESS",
        duration_ms=100.0,
    )
    step = StepResultModel(
        step_order=0,
        step_id="type_user",
        status="SUCCESS",
        duration_ms=50.0,
    )
    act.step_results.append(step)
    plan_run.action_results.append(act)

    saved = repo.save_plan_run(plan_run)
    assert saved.id is not None

    # Tìm lại bằng workflow_id
    found = repo.get_by_workflow_id("wf_repo_01")
    assert found is not None
    assert found.id == saved.id
    assert len(found.action_results) == 1
    assert len(found.action_results[0].step_results) == 1

    # Tìm lại bằng primary key ID
    found_by_id = repo.get_by_id(saved.id)
    assert found_by_id is not None
    assert found_by_id.workflow_id == "wf_repo_01"


def test_repository_save_and_list_snapshots(db_session: Session):
    repo = ExecutionHistoryRepository(db_session)

    snap1 = WorkflowQuerySnapshotModel(
        workflow_id="wf_snap_repo",
        query_type="get_progress",
        status="RUNNING",
        current_node_name="node_1",
        progress_percent=25.0,
    )
    snap2 = WorkflowQuerySnapshotModel(
        workflow_id="wf_snap_repo",
        query_type="get_progress",
        status="RUNNING",
        current_node_name="node_2",
        progress_percent=50.0,
    )

    repo.save_query_snapshot(snap1)
    repo.save_query_snapshot(snap2)

    snapshots = repo.list_snapshots_by_workflow_id("wf_snap_repo")
    assert len(snapshots) == 2


def test_repository_list_runs_with_filter(db_session: Session):
    repo = ExecutionHistoryRepository(db_session)

    run1 = PlanRunModel(
        workflow_id="wf_f1",
        blueprint_id="blueprints/a.yaml",
        run_name="Run Alpha",
        status="SUCCESS",
    )
    run2 = PlanRunModel(
        workflow_id="wf_f2",
        blueprint_id="blueprints/b.yaml",
        run_name="Run Beta",
        status="FAILED",
    )
    repo.save_plan_run(run1)
    repo.save_plan_run(run2)

    # Lọc theo status
    filter_dto = ExecutionHistoryFilterDTO(status="SUCCESS", limit=10, offset=0)
    items, total = repo.list_runs(filter_dto)
    assert total == 1
    assert items[0].workflow_id == "wf_f1"

    # Lọc theo blueprint_id
    filter_dto2 = ExecutionHistoryFilterDTO(blueprint_id="blueprints/b.yaml")
    items2, total2 = repo.list_runs(filter_dto2)
    assert total2 == 1
    assert items2[0].workflow_id == "wf_f2"
