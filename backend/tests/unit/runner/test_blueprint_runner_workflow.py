import asyncio
import uuid
from typing import Any
import pytest
import pytest_asyncio
from temporalio.client import Client
from temporalio.worker import Worker
from temporalio.worker.workflow_sandbox import SandboxedWorkflowRunner, SandboxRestrictions
from temporalio import activity

from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import BlueprintRunnerWorkflow
from backend.app.domains.runner.application.dtos.plan_run_input import PlanRunInput
from backend.app.domains.runner.application.dtos.action_result_dto import ActionResultDTO
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
    ActionExecutionNode,
    TerminalActionDTO,
    BlueprintAssertionDTO,
    SystemClassification,
)
from backend.app.domains.compiler.application.dtos.parsed_action import ParsedActionDTO
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintClassification,
    BlueprintOptions,
    ErrorStrategy,
    ExecutionOptions,
)


# ================================================================
# HELPERS & FIXTURES
# ================================================================

def create_dummy_action(action_id: str, outputs: list[str] = None) -> ParsedActionDTO:
    return ParsedActionDTO(
        action_id=action_id,
        options=ExecutionOptions(),
        interceptors=[],
        steps=[],
        assertions=[],
        outputs=outputs or [],
    )


def create_dummy_terminal_action(
    name: str,
    action_id: str,
    stage: int = 1,
    data_mapping: dict = None,
) -> TerminalActionDTO:
    return TerminalActionDTO(
        name=name,
        stage=stage,
        action_id=action_id,
        parsed_action=create_dummy_action(action_id),
        data_mapping=data_mapping or {},
    )


def create_dummy_node(
    name: str,
    action_id: str,
    stage: int = 1,
    data_mapping: dict = None,
    when: list[str] = None,
    on_error: ErrorStrategy = None,
    rollback_behavior: str = "SKIP",
    compensation_node: TerminalActionDTO = None,
    outputs: list[str] = None,
    options: ExecutionOptions = None,
) -> ActionExecutionNode:
    return ActionExecutionNode(
        name=name,
        stage=stage,
        action_id=action_id,
        parsed_action=create_dummy_action(action_id, outputs=outputs),
        data_mapping=data_mapping or {},
        when=when,
        on_error=on_error or ErrorStrategy(),
        rollback_behavior=rollback_behavior,
        compensation_node=compensation_node,
        options=options,
    )


def create_dummy_blueprint(
    blueprint_id: str = "bp_test",
    init_nodes: list[ActionExecutionNode] = None,
    process_nodes: list[ActionExecutionNode] = None,
    end_nodes: list[ActionExecutionNode] = None,
    fallback_blueprint_id: str = None,
    assertions: list[BlueprintAssertionDTO] = None,
    max_retries: int = 0,
    global_timeout_ms: int = 5000,
) -> ParsedBlueprintDTO:
    return ParsedBlueprintDTO(
        blueprint_id=blueprint_id,
        description="Test blueprint",
        classification=BlueprintClassification(),
        system_classification=SystemClassification(requires_clipboard=False),
        options=BlueprintOptions(max_retries=max_retries, global_timeout_ms=global_timeout_ms),
        inputs=[],
        outputs=[],
        fallback_blueprint_id=fallback_blueprint_id,
        init_nodes=init_nodes or [],
        process_nodes=process_nodes or [],
        end_nodes=end_nodes or [],
        assertions=assertions or [],
    )


def get_test_workflow_runner():
    return SandboxedWorkflowRunner(
        restrictions=SandboxRestrictions.default.with_passthrough_modules("jinja2")
    )


@activity.defn(name="sync_gitops_repo_activity")
async def mock_sync_gitops_default() -> dict:
    return {"synced": True, "branch": "main", "commit_sha": "mock_sha"}


from temporalio.testing import WorkflowEnvironment


@pytest_asyncio.fixture(scope="module")
async def temporal_client():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        yield env.client


# ================================================================
# TEST SUITE: BlueprintRunnerWorkflow
# ================================================================

class TestBlueprintRunnerWorkflow:

    @pytest.mark.asyncio
    async def test_workflow_happy_path(self, temporal_client):
        """1. Kiểm tra luồng chuẩn: Init -> Process -> End -> SUCCESS."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_happy",
            init_nodes=[create_dummy_node("init_step", "act_init", stage=0)],
            process_nodes=[
                create_dummy_node(
                    "login_node",
                    "act_login",
                    stage=1,
                    outputs=["token"],
                ),
                create_dummy_node(
                    "order_node",
                    "act_order",
                    stage=2,
                    data_mapping={"auth_token": "{{ outputs.login_node.token }}"},
                    outputs=["order_id"],
                ),
            ],
            end_nodes=[create_dummy_node("cleanup_node", "act_cleanup", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append((action.action_id, ctx))
            if action.action_id == "act_login":
                return ActionResultDTO(
                    action_name="login_node",
                    action_id=action.action_id,
                    status="SUCCESS",
                    outputs={"token": "secret_token_123"},
                    duration_ms=100.0,
                )
            elif action.action_id == "act_order":
                return ActionResultDTO(
                    action_name="order_node",
                    action_id=action.action_id,
                    status="SUCCESS",
                    outputs={"order_id": "ORD-999"},
                    duration_ms=250.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=50.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_happy", workflow_id=wf_id, inputs={"user": "alice"}),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        assert result.failed_action_id is None
        assert result.error_message is None
        assert result.final_context["inputs"] == {"user": "alice"}
        assert result.final_context["outputs"]["login_node"] == {"token": "secret_token_123"}
        assert result.final_context["outputs"]["order_node"] == {"order_id": "ORD-999"}
        assert len(result.action_results) == 4
        order_call = [c for c in executed_actions if c[0] == "act_order"][0]
        assert order_call[1]["inputs"]["auth_token"] == "secret_token_123"

    @pytest.mark.asyncio
    async def test_workflow_when_condition_skips_node(self, temporal_client):
        """2. Kiểm tra điều kiện when: Bỏ qua node khi when=False và chạy khi when=True."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_when",
            process_nodes=[
                create_dummy_node(
                    "node_skipped",
                    "act_skip",
                    stage=1,
                    when=["inputs.flag == True"],
                ),
                create_dummy_node(
                    "node_run",
                    "act_run",
                    stage=2,
                    when=["inputs.flag == False"],
                ),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=50.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_when", workflow_id=wf_id, inputs={"flag": False}),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        assert "act_skip" not in executed_actions
        assert "act_run" in executed_actions
        assert result.action_results[0].status == "SKIPPED"
        assert result.action_results[1].status == "SUCCESS"

    @pytest.mark.asyncio
    async def test_workflow_business_error_stop(self, temporal_client):
        """3. Kiểm tra Business Error + STOP: dừng ngay, end_nodes vẫn chạy, status FAILED."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_biz_stop",
            process_nodes=[
                create_dummy_node(
                    "validate_node",
                    "act_validate",
                    stage=1,
                    on_error=ErrorStrategy(business_error="STOP"),
                ),
                create_dummy_node(
                    "submit_node",
                    "act_submit",
                    stage=2,
                ),
            ],
            end_nodes=[create_dummy_node("close_tab", "act_close", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            if action.action_id == "act_validate":
                return ActionResultDTO(
                    action_name="validate_node",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_code="OUT_OF_STOCK",
                    error_message="Item is out of stock",
                    duration_ms=60.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=40.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_biz_stop", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "FAILED"
        assert result.failed_action_id == "act_validate"
        assert result.error_message == "Item is out of stock"
        assert "act_submit" not in executed_actions
        assert "act_close" in executed_actions

    @pytest.mark.asyncio
    async def test_workflow_business_error_ignore(self, temporal_client):
        """4. Kiểm tra Business Error + IGNORE: ghi nhận lỗi nhưng tiếp tục chạy node sau."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_biz_ignore",
            process_nodes=[
                create_dummy_node(
                    "optional_banner",
                    "act_banner",
                    stage=1,
                    on_error=ErrorStrategy(business_error="IGNORE"),
                ),
                create_dummy_node(
                    "main_task",
                    "act_main",
                    stage=2,
                ),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            if action.action_id == "act_banner":
                return ActionResultDTO(
                    action_name="optional_banner",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_message="Banner not found",
                    duration_ms=50.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=80.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_biz_ignore", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        assert "act_banner" in executed_actions
        assert "act_main" in executed_actions
        assert "act_clean" in executed_actions

    @pytest.mark.asyncio
    async def test_workflow_saga_rollback_success(self, temporal_client):
        """5. Kiểm tra Saga Rollback: Khi node sau lỗi ROLLBACK, chạy compensate ngược lại."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        comp_node = create_dummy_terminal_action(
            name="cancel_reservation",
            action_id="act_cancel_res",
            data_mapping={"res_id": "{{ outputs.reserve_seat.res_id }}"},
        )

        bp = create_dummy_blueprint(
            blueprint_id="bp_saga_ok",
            process_nodes=[
                create_dummy_node(
                    "reserve_seat",
                    "act_reserve",
                    stage=1,
                    rollback_behavior="COMPENSATE",
                    compensation_node=comp_node,
                    outputs=["res_id"],
                ),
                create_dummy_node(
                    "charge_payment",
                    "act_charge",
                    stage=2,
                    on_error=ErrorStrategy(business_error="ROLLBACK"),
                ),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append((action.action_id, ctx))
            if action.action_id == "act_reserve":
                return ActionResultDTO(
                    action_name="reserve_seat",
                    action_id=action.action_id,
                    status="SUCCESS",
                    has_crossed_commit_point=True,
                    outputs={"res_id": "RES-888"},
                    duration_ms=120.0,
                )
            elif action.action_id == "act_charge":
                return ActionResultDTO(
                    action_name="charge_payment",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_message="Card declined",
                    duration_ms=200.0,
                )
            elif action.action_id == "act_cancel_res":
                return ActionResultDTO(
                    action_name="compensate_cancel_reservation",
                    action_id=action.action_id,
                    status="SUCCESS",
                    duration_ms=100.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=50.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_saga_ok", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "ROLLED_BACK"
        assert result.failed_action_id == "act_charge"
        comp_call = [c for c in executed_actions if c[0] == "act_cancel_res"]
        assert len(comp_call) == 1
        assert comp_call[0][1]["inputs"]["res_id"] == "RES-888"

    @pytest.mark.asyncio
    async def test_workflow_saga_rollback_fatal_barrier(self, temporal_client):
        """6. Kiểm tra Saga Rollback gặp FATAL_BARRIER: dừng rollback ngay, status ROLLBACK_FAILED."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_fatal",
            process_nodes=[
                create_dummy_node(
                    "wire_transfer",
                    "act_wire",
                    stage=1,
                    rollback_behavior="FATAL_BARRIER",
                ),
                create_dummy_node(
                    "send_email",
                    "act_email",
                    stage=2,
                    on_error=ErrorStrategy(business_error="ROLLBACK"),
                ),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=3)],
        )

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            if action.action_id == "act_wire":
                return ActionResultDTO(
                    action_name="wire_transfer",
                    action_id=action.action_id,
                    status="SUCCESS",
                    has_crossed_commit_point=True,
                    duration_ms=100.0,
                )
            elif action.action_id == "act_email":
                return ActionResultDTO(
                    action_name="send_email",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_message="SMTP server unreachable",
                    duration_ms=150.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=30.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_fatal", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "ROLLBACK_FAILED"
        assert result.failed_action_id == "act_email"

    @pytest.mark.asyncio
    async def test_workflow_saga_rollback_skips_uncommitted_node(self, temporal_client):
        """7. Kiểm tra Rollback bỏ qua node COMPENSATE nếu has_crossed_commit_point=False."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        comp_node = create_dummy_terminal_action(name="clean_temp", action_id="act_comp_temp")

        bp = create_dummy_blueprint(
            blueprint_id="bp_uncommitted",
            process_nodes=[
                create_dummy_node(
                    "read_data",
                    "act_read",
                    stage=1,
                    rollback_behavior="COMPENSATE",
                    compensation_node=comp_node,
                ),
                create_dummy_node(
                    "fail_step",
                    "act_fail",
                    stage=2,
                    on_error=ErrorStrategy(business_error="ROLLBACK"),
                ),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=3)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            if action.action_id == "act_read":
                return ActionResultDTO(
                    action_name="read_data",
                    action_id=action.action_id,
                    status="SUCCESS",
                    has_crossed_commit_point=False,
                    duration_ms=80.0,
                )
            elif action.action_id == "act_fail":
                return ActionResultDTO(
                    action_name="fail_step",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_message="Business rule violation",
                    duration_ms=50.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=30.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_uncommitted", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "ROLLED_BACK"
        assert "act_comp_temp" not in executed_actions

    @pytest.mark.asyncio
    async def test_workflow_system_error_retries_and_succeeds(self, temporal_client):
        """8. Kiểm tra System Error được tự động retry (chưa commit) và thành công."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_retry",
            process_nodes=[
                create_dummy_node("flaky_node", "act_flaky", stage=1),
            ],
            end_nodes=[create_dummy_node("cleanup", "act_clean", stage=2)],
            max_retries=2,
        )

        attempt_counter = {"act_flaky": 0}

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            if action.action_id == "act_flaky":
                attempt_counter["act_flaky"] += 1
                if attempt_counter["act_flaky"] == 1:
                    return ActionResultDTO(
                        action_name="flaky_node",
                        action_id=action.action_id,
                        status="FAILED",
                        error_type="SYSTEM",
                        has_crossed_commit_point=False,
                        error_message="Connection reset",
                        duration_ms=100.0,
                    )
                else:
                    return ActionResultDTO(
                        action_name="flaky_node",
                        action_id=action.action_id,
                        status="SUCCESS",
                        duration_ms=100.0,
                    )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=30.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_retry", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        assert attempt_counter["act_flaky"] == 2

    @pytest.mark.asyncio
    async def test_workflow_system_error_exhausted_triggers_fallback(self, temporal_client):
        """9. Kiểm tra System Error hết quota retry -> Chuyển sang Fallback Blueprint."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        primary_bp = create_dummy_blueprint(
            blueprint_id="bp_primary",
            process_nodes=[
                create_dummy_node(
                    "fetch_data",
                    "act_fetch_main",
                    stage=1,
                    on_error=ErrorStrategy(system_error="FALLBACK"),
                ),
            ],
            end_nodes=[create_dummy_node("clean_primary", "act_clean_pri", stage=2)],
            fallback_blueprint_id="bp_backup",
            max_retries=1,
        )

        fallback_bp = create_dummy_blueprint(
            blueprint_id="bp_backup",
            process_nodes=[
                create_dummy_node(
                    "fetch_backup",
                    "act_fetch_alt",
                    stage=1,
                    outputs=["alt_data"],
                ),
            ],
            end_nodes=[create_dummy_node("clean_backup", "act_clean_alt", stage=2)],
            max_retries=0,
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            if bp_id == "bp_primary":
                return primary_bp
            return fallback_bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            if action.action_id == "act_fetch_main":
                return ActionResultDTO(
                    action_name="fetch_data",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="SYSTEM",
                    has_crossed_commit_point=False,
                    error_message="Network unreachable",
                    duration_ms=100.0,
                )
            elif action.action_id == "act_fetch_alt":
                return ActionResultDTO(
                    action_name="fetch_backup",
                    action_id=action.action_id,
                    status="SUCCESS",
                    outputs={"alt_data": "loaded_from_mirror"},
                    duration_ms=150.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=40.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_primary", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS_VIA_FALLBACK"
        assert result.final_context["outputs"]["fetch_backup"] == {"alt_data": "loaded_from_mirror"}
        assert "act_fetch_alt" in executed_actions
        assert "act_clean_pri" in executed_actions
        assert "act_clean_alt" in executed_actions

    @pytest.mark.asyncio
    async def test_workflow_blueprint_assertions(self, temporal_client):
        """10. Kiểm tra Blueprint Assertions: Pass và Fail."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp_assert_pass = create_dummy_blueprint(
            blueprint_id="bp_assert_pass",
            process_nodes=[
                create_dummy_node("calc", "act_calc", stage=1, outputs=["total"]),
            ],
            assertions=[
                BlueprintAssertionDTO(that=["outputs.calc.total == 500"], fail_msg="Total incorrect")
            ],
        )

        bp_assert_fail = create_dummy_blueprint(
            blueprint_id="bp_assert_fail",
            process_nodes=[
                create_dummy_node("calc", "act_calc", stage=1, outputs=["total"]),
            ],
            assertions=[
                BlueprintAssertionDTO(that=["outputs.calc.total > 1000"], fail_msg="Total too low")
            ],
        )

        current_bp = [bp_assert_pass]

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return current_bp[0]

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            return ActionResultDTO(
                action_name="calc",
                action_id=action.action_id,
                status="SUCCESS",
                outputs={"total": 500},
                duration_ms=50.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            # 10a. Assert PASS
            wf_id1 = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_assert_pass", workflow_id=wf_id1),
                id=wf_id1,
                task_queue=task_queue,
            )
            res_pass = await handle.result()
            assert res_pass.status == "SUCCESS"
            assert res_pass.workflow_id == wf_id1

            # 10b. Assert FAIL
            current_bp[0] = bp_assert_fail
            wf_id2 = f"wf-{uuid.uuid4().hex[:8]}"
            handle2 = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_assert_fail", workflow_id=wf_id2),
                id=wf_id2,
                task_queue=task_queue,
            )
            res_fail = await handle2.result()
            assert res_fail.status == "FAILED"
            assert res_fail.error_message == "Total too low"

    @pytest.mark.asyncio
    async def test_workflow_init_node_failure_stops_immediately(self, temporal_client):
        """11. Kiểm tra Init node lỗi: Dừng ngay, process nodes không chạy, end nodes vẫn chạy."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_init_fail",
            init_nodes=[create_dummy_node("open_app", "act_open", stage=0)],
            process_nodes=[create_dummy_node("do_work", "act_work", stage=1)],
            end_nodes=[create_dummy_node("close_all", "act_close", stage=2)],
        )

        executed_actions = []

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            executed_actions.append(action.action_id)
            if action.action_id == "act_open":
                return ActionResultDTO(
                    action_name="open_app",
                    action_id=action.action_id,
                    status="FAILED",
                    error_message="Cannot open application",
                    duration_ms=100.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=30.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_init_fail", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "FAILED"
        assert result.failed_action_id == "act_open"
        assert "act_work" not in executed_actions
        assert "act_close" in executed_actions

    @pytest.mark.asyncio
    async def test_workflow_transient_error_retries_action_directly(self, temporal_client):
        """12. Kiểm tra lỗi Transient (PW_TIMEOUT): Retry action trực tiếp, KHÔNG chạy lại Init."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_transient_retry",
            init_nodes=[create_dummy_node("open_app", "act_open", stage=0)],
            process_nodes=[create_dummy_node("do_work", "act_work", stage=1)],
            end_nodes=[],
            max_retries=2,
        )

        attempts = {"act_open": 0, "act_work": 0}

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            attempts[action.action_id] += 1
            if action.action_id == "act_work" and attempts["act_work"] == 1:
                # Lần 1: Bị PW_TIMEOUT (Transient)
                return ActionResultDTO(
                    action_name="do_work",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="SYSTEM",
                    error_code="PW_TIMEOUT",
                    error_message="Timeout waiting for element",
                    duration_ms=50.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=20.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_transient_retry", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        # Init chỉ chạy đúng 1 lần (không bị Re-Init lãng phí)
        assert attempts["act_open"] == 1
        # Action work được retry lần 2 thành công
        assert attempts["act_work"] == 2

    @pytest.mark.asyncio
    async def test_workflow_environment_crash_recovers_via_reinit(self, temporal_client):
        """13. Kiểm tra lỗi Environment Crash (APP_CRASHED): Tự động Re-Init lại app rồi retry action."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_crash_recovery",
            init_nodes=[create_dummy_node("open_app", "act_open", stage=0)],
            process_nodes=[create_dummy_node("do_work", "act_work", stage=1)],
            end_nodes=[],
            max_retries=2,
        )

        attempts = {"act_open": 0, "act_work": 0}

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            attempts[action.action_id] += 1
            if action.action_id == "act_work" and attempts["act_work"] == 1:
                # Lần 1: App bị crash (APP_CRASHED)
                return ActionResultDTO(
                    action_name="do_work",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="SYSTEM",
                    error_code="APP_CRASHED",
                    error_message="Desktop process terminated unexpectedly",
                    duration_ms=50.0,
                )
            return ActionResultDTO(
                action_name=action.action_id,
                action_id=action.action_id,
                status="SUCCESS",
                duration_ms=20.0,
            )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_crash_recovery", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "SUCCESS"
        # act_open phải chạy 2 lần (lần 1 lúc đầu, lần 2 Re-Init khi crash)
        assert attempts["act_open"] == 2
        # act_work chạy 2 lần (lần 1 fail, lần 2 sau khi Re-Init thành công)
        assert attempts["act_work"] == 2

    @pytest.mark.asyncio
    async def test_workflow_reinit_failure_stops_workflow(self, temporal_client):
        """14. Kiểm tra khi Re-Init thất bại: Dừng workflow với trạng thái FAILED."""
        task_queue = f"tq-{uuid.uuid4().hex[:8]}"

        bp = create_dummy_blueprint(
            blueprint_id="bp_reinit_fail",
            init_nodes=[create_dummy_node("open_app", "act_open", stage=0)],
            process_nodes=[create_dummy_node("do_work", "act_work", stage=1)],
            end_nodes=[],
            max_retries=2,
        )

        attempts = {"act_open": 0, "act_work": 0}

        @activity.defn(name="compile_blueprint_activity")
        async def mock_compile(bp_id: str) -> ParsedBlueprintDTO:
            return bp

        @activity.defn(name="execute_action_activity")
        async def mock_execute(action: ParsedActionDTO, ctx: dict, browser_config: Any = None) -> ActionResultDTO:
            attempts[action.action_id] += 1
            if action.action_id == "act_work":
                return ActionResultDTO(
                    action_name="do_work",
                    action_id=action.action_id,
                    status="FAILED",
                    error_type="SYSTEM",
                    error_code="APP_CRASHED",
                    error_message="Desktop process terminated",
                    duration_ms=50.0,
                )
            if action.action_id == "act_open":
                if attempts["act_open"] == 1:
                    return ActionResultDTO(
                        action_name="open_app",
                        action_id=action.action_id,
                        status="SUCCESS",
                        duration_ms=20.0,
                    )
                else:
                    # Lần 2 (Re-Init): Bị fail không mở được app
                    return ActionResultDTO(
                        action_name="open_app",
                        action_id=action.action_id,
                        status="FAILED",
                        error_type="SYSTEM",
                        error_code="APP_LAUNCH_FAILED",
                        error_message="Cannot reopen app",
                        duration_ms=20.0,
                    )

        async with Worker(
            temporal_client,
            task_queue=task_queue,
            workflows=[BlueprintRunnerWorkflow],
            activities=[mock_sync_gitops_default, mock_compile, mock_execute],
            workflow_runner=get_test_workflow_runner(),
        ):
            wf_id = f"wf-{uuid.uuid4().hex[:8]}"
            handle = await temporal_client.start_workflow(
                BlueprintRunnerWorkflow.run,
                PlanRunInput(blueprint_id="bp_reinit_fail", workflow_id=wf_id),
                id=wf_id,
                task_queue=task_queue,
            )
            result = await handle.result()

        assert result.status == "FAILED"
        assert attempts["act_open"] >= 2


