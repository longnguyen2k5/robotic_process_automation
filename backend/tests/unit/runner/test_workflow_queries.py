from __future__ import annotations

from backend.app.domains.execution_history.application.dtos.workflow_query_dtos import (
    WorkflowProgressDTO,
    WorkflowRuntimeStateDTO,
)
from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)
from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import (
    BlueprintRunnerWorkflow,
)


def test_blueprint_runner_workflow_initial_queries():
    """Kiểm tra giá trị mặc định của các query khi workflow mới khởi tạo"""
    wf = BlueprintRunnerWorkflow()

    # 1. Query progress ban đầu
    progress = wf.get_progress()
    assert isinstance(progress, WorkflowProgressDTO)
    assert progress.phase == "NOT_STARTED"
    assert progress.status == "PENDING"
    assert progress.progress_percent == 0.0
    assert progress.completed_nodes_count == 0
    assert progress.total_nodes_count == 0
    assert progress.current_node_name is None

    # 2. Query runtime state
    state = wf.get_runtime_state()
    assert isinstance(state, WorkflowRuntimeStateDTO)
    assert state.status == "PENDING"
    assert state.phase == "NOT_STARTED"
    assert state.action_results == []
    assert state.context_snapshot == {}

    # 3. Query context
    context = wf.get_context()
    assert context == {}

    # 4. Query action results
    results = wf.get_action_results()
    assert results == []


def test_blueprint_runner_workflow_state_updates():
    """Kiểm tra cập nhật state và các query tương ứng"""
    wf = BlueprintRunnerWorkflow()
    wf._workflow_id = "wf_123"
    wf._blueprint_id = "test_bp"
    wf._status = "RUNNING"
    wf._phase = "PROCESS"
    wf._current_node_name = "login_node"
    wf._total_nodes_count = 4
    wf._completed_nodes_count = 2
    wf._global_context = {"inputs": {"user": "admin"}, "outputs": {"login": {"token": "123"}}}
    wf._total_duration_ms = 1500.0

    act_result = ActionResultDTO(
        action_name="login_node",
        action_id="actions/login.yaml",
        status="SUCCESS",
        duration_ms=500.0,
    )
    wf._action_results.append(act_result)

    # Kiểm tra get_progress
    progress = wf.get_progress()
    assert progress.workflow_id == "wf_123"
    assert progress.blueprint_id == "test_bp"
    assert progress.phase == "PROCESS"
    assert progress.status == "RUNNING"
    assert progress.current_node_name == "login_node"
    assert progress.completed_nodes_count == 2
    assert progress.total_nodes_count == 4
    assert progress.progress_percent == 50.0
    assert progress.elapsed_duration_ms == 1500.0

    # Kiểm tra get_runtime_state
    state = wf.get_runtime_state()
    assert state.current_node_name == "login_node"
    assert state.progress_percent == 50.0
    assert len(state.action_results) == 1
    assert state.context_snapshot["inputs"]["user"] == "admin"

    # Kiểm tra get_context & get_action_results
    assert wf.get_context() == wf._global_context
    assert len(wf.get_action_results()) == 1
