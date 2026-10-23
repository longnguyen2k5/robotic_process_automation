from __future__ import annotations

from backend.app.domains.execution_history.application.dtos.workflow_query_dtos import (
    WorkflowProgressDTO,
    WorkflowRuntimeStateDTO,
)
from backend.app.domains.execution_history.application.mappers.execution_history_mapper import (
    ExecutionHistoryMapper,
)
from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)
from backend.app.domains.runner.application.dtos.plan_result_dto import (
    PlanResultDTO,
)
from backend.app.domains.runner.application.dtos.step_result_dto import (
    StepIterationResultDTO,
    StepResultDTO,
)
from backend.app.infrastructure.database.models import (
    PlanRunModel,
)


def test_mapper_from_plan_result_to_model():
    """Kiểm tra mapping từ PlanResultDTO sang PlanRunModel và cây con"""
    iter_dto = StepIterationResultDTO(
        loop_index=0,
        loop_item_repr="item_0",
        status="SUCCESS",
        duration_ms=10.0,
        extracted_data={"title": "test"},
    )
    step_dto = StepResultDTO(
        step_order=0,
        step_id="step_click",
        status="SUCCESS",
        duration_ms=50.0,
        iterations=[iter_dto],
    )
    action_dto = ActionResultDTO(
        action_name="step_node",
        action_id="actions/step.yaml",
        status="SUCCESS",
        duration_ms=100.0,
        outputs={"key": "val"},
        has_crossed_commit_point=True,
        step_results=[step_dto],
    )
    plan_result = PlanResultDTO(
        blueprint_id="blueprints/test.yaml",
        workflow_id="wf_test_999",
        status="SUCCESS",
        total_duration_ms=200.0,
        final_context={"outputs": {"step_node": {"key": "val"}}},
        action_results=[action_dto],
    )

    model = ExecutionHistoryMapper.from_plan_result_to_model(
        plan_result=plan_result,
        run_name="My Run",
        inputs={"param": 1},
        triggered_by="operator",
    )

    assert isinstance(model, PlanRunModel)
    assert model.workflow_id == "wf_test_999"
    assert model.blueprint_id == "blueprints/test.yaml"
    assert model.run_name == "My Run"
    assert model.inputs == {"param": 1}
    assert model.triggered_by == "operator"
    assert model.status == "SUCCESS"
    assert model.total_duration_ms == 200.0
    assert len(model.action_results) == 1

    act_model = model.action_results[0]
    assert act_model.action_name == "step_node"
    assert act_model.status == "SUCCESS"
    assert act_model.has_crossed_commit_point is True
    assert len(act_model.step_results) == 1

    step_model = act_model.step_results[0]
    assert step_model.step_id == "step_click"
    assert len(step_model.iterations) == 1
    assert step_model.iterations[0].extracted_data == {"title": "test"}

    # Chuyển đổi ngược lại DTO
    converted_dto = ExecutionHistoryMapper.to_plan_result_dto(model)
    assert converted_dto.workflow_id == plan_result.workflow_id
    assert len(converted_dto.action_results) == 1
    assert converted_dto.action_results[0].action_name == "step_node"


def test_mapper_from_progress_dto_to_snapshot_model():
    """Kiểm tra mapping từ WorkflowProgressDTO sang WorkflowQuerySnapshotModel"""
    progress = WorkflowProgressDTO(
        workflow_id="wf_snap_1",
        blueprint_id="test_bp",
        phase="PROCESS",
        status="RUNNING",
        current_node_name="node_search",
        completed_nodes_count=3,
        total_nodes_count=6,
        progress_percent=50.0,
        elapsed_duration_ms=3000.0,
    )

    snapshot = ExecutionHistoryMapper.from_progress_dto_to_snapshot_model(
        progress=progress, plan_run_id="run_123"
    )

    assert snapshot.workflow_id == "wf_snap_1"
    assert snapshot.plan_run_id == "run_123"
    assert snapshot.query_type == "get_progress"
    assert snapshot.status == "RUNNING"
    assert snapshot.current_node_name == "node_search"
    assert snapshot.progress_percent == 50.0
    assert snapshot.payload["phase"] == "PROCESS"


def test_mapper_from_runtime_state_to_snapshot_model():
    """Kiểm tra mapping từ WorkflowRuntimeStateDTO sang WorkflowQuerySnapshotModel"""
    state = WorkflowRuntimeStateDTO(
        workflow_id="wf_snap_2",
        blueprint_id="test_bp",
        status="RUNNING",
        phase="PROCESS",
        current_node_name="node_x",
        progress_percent=75.0,
        total_nodes_count=4,
        completed_nodes_count=3,
        context_snapshot={"inputs": {"a": 1}},
    )

    snapshot = ExecutionHistoryMapper.from_runtime_state_to_snapshot_model(
        state=state, plan_run_id="run_456"
    )

    assert snapshot.workflow_id == "wf_snap_2"
    assert snapshot.plan_run_id == "run_456"
    assert snapshot.query_type == "get_runtime_state"
    assert snapshot.context_snapshot == {"inputs": {"a": 1}}
    assert snapshot.progress_percent == 75.0
