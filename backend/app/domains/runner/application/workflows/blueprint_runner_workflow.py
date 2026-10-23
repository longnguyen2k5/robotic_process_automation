from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from backend.app.core import config
    from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
        ActionExecutionNode,
        ParsedBlueprintDTO,
    )
    from backend.app.domains.compiler.domain.schemas.blueprint import (
        ExecutionOptions,
    )
    from backend.app.domains.compiler.application.expression_evaluator import (
        ExpressionEvaluator,
    )
    from backend.app.domains.compiler.application.template_engine import (
        TemplateEngine,
    )
    from backend.app.domains.execution_history.application.dtos.workflow_query_dtos import (
        WorkflowProgressDTO,
        WorkflowRuntimeStateDTO,
    )
    from backend.app.domains.runner.application.dtos.action_result_dto import (
        ActionResultDTO,
    )
    from backend.app.domains.runner.application.dtos.plan_result_dto import (
        PlanResultDTO,
    )
    from backend.app.domains.runner.application.dtos.plan_run_input import (
        PlanRunInput,
    )

# 1. Nhóm lỗi tạm thời trên UI / Mạng -> CHỈ CẦN RETRY CHÍNH ACTION ĐÓ (Giữ nguyên app)
_TRANSIENT_UI_ERRORS = frozenset({
    "PW_TIMEOUT",
    "ELEMENT_NOT_FOUND",
    "ELEMENT_NOT_INTERACTABLE",
    "PW_NETWORK_ERROR",
    "VISION_TEMPLATE_NOT_FOUND",
    "OCR_TEXT_NOT_FOUND",
    "EXTRACT_FAILED",
    "CLIPBOARD_ERROR",
    "TIMEOUT",
    "UNKNOWN_ERROR",
})

# 2. Nhóm lỗi sập môi trường vật lý -> PHẢI CHẠY LẠI INIT ĐỂ MỞ LẠI ỨNG DỤNG RỒI MỚI RETRY
_ENVIRONMENT_BREAKDOWN_ERRORS = frozenset({
    "PW_CRASH",
    "APP_CRASHED",
    "APP_HUNG",
    "WINDOW_NOT_FOUND",
    "SCOPE_NOT_FOUND",
    "BROWSER_PROFILE_LOCKED",
    "APP_LAUNCH_FAILED",
})


@workflow.defn(name="BlueprintRunnerWorkflow")
class BlueprintRunnerWorkflow:
    """
    Temporal Workflow điều phối thực thi Blueprint theo Saga Pattern & ReFramework Recovery.

    Luồng chính:
        1. Compile blueprint (Activity I/O) & Khóa Host-Affinity (Worker-Specific Task Queue)
        2. Chạy 3 pha: init → process → end
        3. Xử lý lỗi: BUSINESS → ROLLBACK (Saga) / STOP / IGNORE
                       SYSTEM  → RETRY (Transient / Re-Init / Host Failover) → FALLBACK / STOP
        4. Assertions cuối Blueprint
        5. Trả PlanResultDTO
    """

    def __init__(self) -> None:
        self._workflow_id: str = ""
        self._blueprint_id: str = ""
        self._status: str = "PENDING"
        self._phase: str = "NOT_STARTED"
        self._current_node_name: str | None = None
        self._total_nodes_count: int = 0
        self._completed_nodes_count: int = 0
        self._action_results: list[ActionResultDTO] = []
        self._global_context: dict[str, Any] = {}
        self._error_message: str | None = None
        self._start_time_ms: float = 0.0
        self._total_duration_ms: float = 0.0

        # Quản lý Host-Affinity và Failover
        self._current_host_id: str = ""
        self._current_host_queue: str | None = None
        self._failed_hosts: list[str] = []

    # ================================================================
    # WORKFLOW QUERIES (Truy vấn tiến độ thời gian thực & Snapshot)
    # ================================================================
    @workflow.query(name="get_progress")
    def get_progress(self) -> WorkflowProgressDTO:
        """Truy vấn tiến độ thực thi hiện tại của Workflow"""
        progress_pct = 0.0
        if self._total_nodes_count > 0:
            progress_pct = round(
                (self._completed_nodes_count / self._total_nodes_count) * 100, 2
            )

        return WorkflowProgressDTO(
            workflow_id=self._workflow_id,
            blueprint_id=self._blueprint_id,
            phase=self._phase,  # type: ignore
            status=self._status,  # type: ignore
            current_node_name=self._current_node_name,
            completed_nodes_count=self._completed_nodes_count,
            total_nodes_count=self._total_nodes_count,
            progress_percent=progress_pct,
            elapsed_duration_ms=self._total_duration_ms,
            error_message=self._error_message,
        )

    @workflow.query(name="get_runtime_state")
    def get_runtime_state(self) -> WorkflowRuntimeStateDTO:
        """Truy vấn toàn bộ ảnh chụp nhanh trạng thái chạy hiện tại"""
        progress_pct = 0.0
        if self._total_nodes_count > 0:
            progress_pct = round(
                (self._completed_nodes_count / self._total_nodes_count) * 100, 2
            )

        return WorkflowRuntimeStateDTO(
            workflow_id=self._workflow_id,
            blueprint_id=self._blueprint_id,
            status=self._status,
            phase=self._phase,
            current_node_name=self._current_node_name,
            progress_percent=progress_pct,
            total_nodes_count=self._total_nodes_count,
            completed_nodes_count=self._completed_nodes_count,
            action_results=list(self._action_results),
            context_snapshot=dict(self._global_context),
            error_message=self._error_message,
        )

    @workflow.query(name="get_context")
    def get_context(self) -> dict[str, Any]:
        """Truy vấn nhanh ngữ cảnh runtime (inputs/outputs)"""
        return dict(self._global_context)

    @workflow.query(name="get_action_results")
    def get_action_results(self) -> list[ActionResultDTO]:
        """Truy vấn danh sách kết quả action đã hoàn thành cho đến thời điểm hiện tại"""
        return list(self._action_results)

    # ================================================================
    # MAIN WORKFLOW ENTRYPOINT
    # ================================================================
    @workflow.run
    async def run(self, plan_input: PlanRunInput) -> PlanResultDTO:
        actual_wf_id = workflow.info().workflow_id or plan_input.workflow_id
        self._workflow_id = actual_wf_id
        self._blueprint_id = plan_input.blueprint_id
        self._status = "RUNNING"
        self._phase = "INIT"

        workflow.logger.info(
            f"🏁 Bắt đầu Plan '{plan_input.run_name or plan_input.blueprint_id}' (WF: {actual_wf_id})"
        )

        # 0. Tự động ghi nhận bản ghi khởi chạy vào Database (Push-based Auto Registration)
        try:
            await workflow.execute_activity(
                "record_workflow_start_activity",
                args=[{
                    "workflow_id": actual_wf_id,
                    "blueprint_id": plan_input.blueprint_id,
                    "run_name": plan_input.run_name,
                    "inputs": plan_input.inputs,
                    "change_id": plan_input.change_id,
                    "schedule_id": plan_input.schedule_id,
                    "batch_id": plan_input.batch_id,
                    "triggered_by": plan_input.triggered_by,
                }],
                start_to_close_timeout=timedelta(seconds=15),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
        except Exception as start_err:
            workflow.logger.warning(
                f"ℹ️ Bỏ qua auto-register DB start (chưa đăng ký activity hoặc lỗi DB): {start_err}"
            )

        final_plan_result: PlanResultDTO | None = None

        try:
            # 0. Khóa Host-Affinity (Acquire máy Worker TRƯỚC TIÊN để độc quyền máy)
            try:
                host_info = await workflow.execute_activity(
                    "acquire_host_activity",
                    args=[actual_wf_id, self._failed_hosts],
                    start_to_close_timeout=timedelta(hours=4),
                    heartbeat_timeout=timedelta(seconds=20),
                    retry_policy=RetryPolicy(maximum_attempts=3),
                )
                self._current_host_id = host_info.get("host_id", "")
                self._current_host_queue = host_info.get("host_task_queue")
                workflow.logger.info(
                    f"🎯 Đã khóa Host Affinity trên máy '{self._current_host_id}' (queue: '{self._current_host_queue}') cho Workflow '{actual_wf_id}'"
                )
            except Exception as e:
                workflow.logger.info(
                    f"ℹ️ Tiếp tục chạy trên queue mặc định của workflow (không phân tách host queue): {e}"
                )
                self._current_host_queue = None

            # 1. Đồng bộ GitOps repo từ Remote (sau khi đã khóa máy an toàn, tránh xung đột git lock)
            await workflow.execute_activity(
                "sync_gitops_repo_activity",
                start_to_close_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(
                    maximum_attempts=3,
                    initial_interval=timedelta(seconds=1),
                    backoff_coefficient=2.0,
                ),
            )

            # 2. Compile Blueprint (Activity vì Temporal CẤM Workflow đọc file I/O)
            blueprint: ParsedBlueprintDTO = await workflow.execute_activity(
                "compile_blueprint_activity",
                args=[plan_input.blueprint_id],
                result_type=ParsedBlueprintDTO,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )

            # 2.1 Apply runtime options override (ví dụ: dry_run từ dispatcher)
            options_override = plan_input.inputs.get("_options_override")
            if options_override and isinstance(options_override, dict):
                valid_overrides = {
                    k: v
                    for k, v in options_override.items()
                    if hasattr(blueprint.options, k)
                }
                if valid_overrides:
                    updated_opts = blueprint.options.model_copy(update=valid_overrides)
                    blueprint = dataclasses.replace(blueprint, options=updated_opts)

            # 2. Khởi tạo Global Context & thống kê tổng số node
            global_context: dict[str, Any] = {
                "inputs": plan_input.inputs,
                "outputs": {},
            }
            self._global_context = global_context
            self._total_nodes_count = (
                len(blueprint.init_nodes)
                + len(blueprint.process_nodes)
                + len(blueprint.end_nodes)
            )

            # 3. Chạy Blueprint
            result = await self._execute_blueprint(
                blueprint=blueprint,
                global_context=global_context,
                is_fallback=False,
                workflow_id=actual_wf_id,
            )

            self._status = result.status
            self._phase = "COMPLETED" if "SUCCESS" in result.status else "FAILED"
            self._total_duration_ms = result.total_duration_ms
            self._error_message = result.error_message
            self._current_node_name = None
            final_plan_result = result

            workflow.logger.info(
                f"{'✅' if 'SUCCESS' in result.status else '❌'} "
                f"Kết thúc Plan → {result.status} ({result.total_duration_ms:.0f}ms)"
            )

            return result

        except Exception as e:
            workflow.logger.error(
                f"❌ Blueprint '{plan_input.blueprint_id}' gặp sự cố dừng khẩn cấp: {e}"
            )
            self._status = "FAILED"
            self._phase = "FAILED"
            self._error_message = str(e)
            error_dto = PlanResultDTO(
                blueprint_id=plan_input.blueprint_id,
                workflow_id=actual_wf_id,
                status="FAILED",
                error_message=str(e),
                total_duration_ms=0.0,
                action_results=list(self._action_results),
            )
            final_plan_result = error_dto
            return error_dto
        finally:
            # Tự động lưu toàn bộ kết quả vào Database (Push-based Finish)
            try:
                res_to_save = final_plan_result or PlanResultDTO(
                    blueprint_id=plan_input.blueprint_id,
                    workflow_id=actual_wf_id,
                    status=self._status if self._status != "RUNNING" else "FAILED",
                    error_message=self._error_message,
                    total_duration_ms=self._total_duration_ms,
                    action_results=list(self._action_results),
                    final_context=dict(self._global_context),
                )
                await workflow.execute_activity(
                    "record_workflow_finish_activity",
                    args=[{
                        "workflow_id": actual_wf_id,
                        "plan_result": dataclasses.asdict(res_to_save),
                        "run_name": plan_input.run_name,
                        "inputs": plan_input.inputs,
                        "change_id": plan_input.change_id,
                        "schedule_id": plan_input.schedule_id,
                        "batch_id": plan_input.batch_id,
                        "triggered_by": plan_input.triggered_by,
                    }],
                    start_to_close_timeout=timedelta(seconds=30),
                    retry_policy=RetryPolicy(maximum_attempts=2),
                )
            except Exception as fin_err:
                workflow.logger.warning(
                    f"ℹ️ Bỏ qua auto-register DB finish (chưa đăng ký activity hoặc lỗi DB): {fin_err}"
                )

            # Giải phóng Host Lock khi Workflow kết thúc (dù thành công, thất bại hay bị hủy)
            if self._current_host_queue:
                try:
                    await workflow.execute_activity(
                        "release_host_activity",
                        args=[actual_wf_id],
                        task_queue=self._current_host_queue,
                        start_to_close_timeout=timedelta(seconds=30),
                        retry_policy=RetryPolicy(maximum_attempts=3),
                    )
                    workflow.logger.info(
                        f"🔓 Đã giải phóng quyền sở hữu máy '{self._current_host_id}' (queue: '{self._current_host_queue}') cho Workflow '{actual_wf_id}'"
                    )
                except Exception as rel_err:
                    workflow.logger.warning(
                        f"⚠️ Lỗi giải phóng host '{self._current_host_id}' ({self._current_host_queue}): {rel_err}"
                    )

    # ================================================================
    # ORCHESTRATOR CHÍNH: Điều phối 3 pha init → process → end
    # ================================================================
    async def _execute_blueprint(
        self,
        blueprint: ParsedBlueprintDTO,
        global_context: dict[str, Any],
        is_fallback: bool,
        workflow_id: str,
    ) -> PlanResultDTO:

        action_results: list[ActionResultDTO] = []
        # Lịch sử các action đã SUCCESS (dùng cho Saga Rollback khi BUSINESS error)
        committed_history: list[tuple[ActionExecutionNode, ActionResultDTO]] = []

        plan_status = "SUCCESS"
        failed_action_id: str | None = None
        error_message: str | None = None
        total_duration_ms: float = 0.0

        # Kết quả fallback (nếu có)
        fallback_result: PlanResultDTO | None = None

        try:
            # ============ PHASE 1: INIT ============
            self._phase = "INIT"
            for node in blueprint.init_nodes:
                self._current_node_name = node.name
                result = await self._execute_node(
                    node=node,
                    global_context=global_context,
                    options=blueprint.options,
                    blueprint=blueprint,
                    is_init_node=True,
                )
                action_results.append(result)
                self._action_results.append(result)
                total_duration_ms += result.duration_ms
                self._total_duration_ms = total_duration_ms
                self._completed_nodes_count += 1

                if result.status == "FAILED":
                    plan_status = "FAILED"
                    failed_action_id = node.action_id
                    error_message = result.error_message
                    self._error_message = error_message
                    break

            # ============ PHASE 2: PROCESS ============
            if plan_status == "SUCCESS":
                self._phase = "PROCESS"
                for node in blueprint.process_nodes:
                    self._current_node_name = node.name
                    result = await self._execute_node(
                        node=node,
                        global_context=global_context,
                        options=blueprint.options,
                        blueprint=blueprint,
                        is_init_node=False,
                    )
                    action_results.append(result)
                    self._action_results.append(result)
                    total_duration_ms += result.duration_ms
                    self._total_duration_ms = total_duration_ms
                    self._completed_nodes_count += 1

                    if result.status == "SKIPPED":
                        continue

                    if result.status == "SUCCESS":
                        committed_history.append((node, result))
                        continue

                    # ---- XỬ LÝ LỖI ----
                    failed_action_id = node.action_id
                    error_message = result.error_message
                    self._error_message = error_message

                    # 1. LỖI BUSINESS -> SAGA ROLLBACK / STOP / IGNORE (Tuyệt đối không retry kỹ thuật)
                    if result.error_type == "BUSINESS":
                        plan_status = self._handle_business_error(
                            node, result, committed_history
                        )

                        if plan_status == "IGNORE":
                            committed_history.append((node, result))
                            plan_status = "SUCCESS"
                            continue

                        if plan_status == "NEED_ROLLBACK":
                            self._phase = "ROLLBACK"
                            rollback_ok = await self._saga_rollback(
                                committed_history,
                                global_context,
                                blueprint.options,
                                action_results,
                            )
                            plan_status = (
                                "ROLLED_BACK"
                                if rollback_ok
                                else "ROLLBACK_FAILED"
                            )

                        break  # STOP, ROLLED_BACK, ROLLBACK_FAILED → thoát loop

                    # 2. LỖI SYSTEM ĐÃ HẾT RETRY QUOTA HOẶC ĐÃ COMMIT -> SYSTEM STRATEGY (FALLBACK / STOP)
                    elif result.error_type == "SYSTEM":
                        strategy = node.on_error.system_error

                        if strategy == "FALLBACK" and blueprint.fallback_blueprint_id:
                            self._phase = "FALLBACK"
                            fallback_result = await self._run_fallback(
                                blueprint.fallback_blueprint_id,
                                global_context,
                                workflow_id=workflow_id,
                            )
                        else:
                            plan_status = "FAILED"

                        break

            # ============ ASSERTIONS (chỉ khi SUCCESS và chưa fallback) ============
            if plan_status == "SUCCESS" and not fallback_result:
                self._phase = "ASSERTIONS"
                for assertion in blueprint.assertions:
                    passed = ExpressionEvaluator.evaluate(
                        assertion.that, global_context
                    )
                    if not passed:
                        plan_status = "FAILED"
                        error_message = (
                            assertion.fail_msg
                            or f"Blueprint assertion thất bại: {assertion.that}"
                        )
                        self._error_message = error_message
                        break

        finally:
            # ============ PHASE 3: END (luôn chạy dọn dẹp) ============
            self._phase = "END"
            for node in blueprint.end_nodes:
                self._current_node_name = node.name
                try:
                    result = await self._execute_node(
                        node=node,
                        global_context=global_context,
                        options=blueprint.options,
                        blueprint=blueprint,
                        is_init_node=False,
                    )
                    action_results.append(result)
                    self._action_results.append(result)
                    total_duration_ms += result.duration_ms
                    self._total_duration_ms = total_duration_ms
                    self._completed_nodes_count += 1
                except Exception as e:
                    workflow.logger.error(
                        f"⚠️ End node '{node.name}' lỗi: {e!s}. Tiếp tục cleanup..."
                    )

            # Thu hồi toàn bộ tài nguyên session (cửa sổ desktop, CDP browsers) trên máy thực thi khi Blueprint kết thúc
            if self._current_host_queue:
                try:
                    await workflow.execute_activity(
                        "cleanup_session_activity",
                        start_to_close_timeout=timedelta(seconds=15),
                        task_queue=self._current_host_queue,
                        retry_policy=RetryPolicy(maximum_attempts=2),
                    )
                except Exception as e:
                    workflow.logger.info(
                        f"ℹ️ Dọn dẹp session sau Blueprint: {e}"
                    )

        # ============ ĐÓNG GÓI KẾT QUẢ ============
        if fallback_result:
            return PlanResultDTO(
                blueprint_id=blueprint.blueprint_id,
                workflow_id=workflow_id,
                status=(
                    "SUCCESS_VIA_FALLBACK"
                    if "SUCCESS" in fallback_result.status
                    else "FAILED"
                ),
                failed_action_id=failed_action_id,
                error_message=error_message,
                final_context=fallback_result.final_context,
                total_duration_ms=total_duration_ms
                + fallback_result.total_duration_ms,
                action_results=action_results + fallback_result.action_results,
            )

        final_status = plan_status
        if is_fallback and plan_status == "SUCCESS":
            final_status = "SUCCESS_VIA_FALLBACK"

        return PlanResultDTO(
            blueprint_id=blueprint.blueprint_id,
            workflow_id=workflow_id,
            status=final_status,
            failed_action_id=failed_action_id,
            error_message=error_message,
            final_context=global_context,
            total_duration_ms=total_duration_ms,
            action_results=action_results,
        )

    # ================================================================
    # HELPER: CHẠY LẠI TOÀN BỘ INIT NODES (ReFramework Recovery)
    # ================================================================
    async def _execute_init_nodes(
        self,
        blueprint: ParsedBlueprintDTO,
        global_context: dict[str, Any],
    ) -> bool:
        """
        Chạy lại toàn bộ init_nodes để phục hồi môi trường sau khi app/browser bị crash.
        Cập nhật lại outputs vào global_context.
        """
        workflow.logger.warning(
            f"🔄 [ReFramework] Kích hoạt Re-Init trên host '{self._current_host_id or 'default'}' để khôi phục môi trường..."
        )
        if self._current_host_queue:
            try:
                await workflow.execute_activity(
                    "cleanup_session_activity",
                    start_to_close_timeout=timedelta(seconds=15),
                    task_queue=self._current_host_queue,
                    retry_policy=RetryPolicy(maximum_attempts=1),
                )
            except Exception:
                pass
        for node in blueprint.init_nodes:
            res = await self._execute_node(
                node=node,
                global_context=global_context,
                options=blueprint.options,
                blueprint=blueprint,
                is_init_node=True,
            )
            if res.status == "FAILED":
                workflow.logger.error(
                    f"❌ Re-Init node '{node.name}' thất bại: {res.error_message}"
                )
                return False
        return True

    # ================================================================
    # HELPER: CHUYỂN GIAO SANG MÁY KHÁC (Host Failover)
    # ================================================================
    async def _handle_host_failover(
        self,
        blueprint: ParsedBlueprintDTO,
        global_context: dict[str, Any],
    ) -> bool:
        old_queue = self._current_host_queue
        if self._current_host_id:
            self._failed_hosts.append(self._current_host_id)
            if old_queue:
                try:
                    await workflow.execute_activity(
                        "release_host_activity",
                        args=[self._workflow_id],
                        task_queue=old_queue,
                        start_to_close_timeout=timedelta(seconds=10),
                    )
                except Exception:
                    pass

        workflow.logger.warning(
            f"🚨 Kích hoạt Host Failover! Tìm máy thay thế (đã loại trừ: {self._failed_hosts})..."
        )
        try:
            host_info = await workflow.execute_activity(
                "acquire_host_activity",
                args=[self._workflow_id, self._failed_hosts],
                start_to_close_timeout=timedelta(hours=4),
                heartbeat_timeout=timedelta(seconds=20),
                retry_policy=RetryPolicy(maximum_attempts=2),
            )
            self._current_host_id = host_info.get("host_id", "")
            self._current_host_queue = host_info.get("host_task_queue")
            workflow.logger.info(
                f"✅ Đã kết nối với máy mới: '{self._current_host_id}' (queue: '{self._current_host_queue}') cho Workflow '{self._workflow_id}'"
            )
            # Khởi tạo lại toàn bộ Init trên máy mới!
            return await self._execute_init_nodes(
                blueprint=blueprint,
                global_context=global_context,
            )
        except Exception as e:
            workflow.logger.error(
                f"❌ Host Failover thất bại (không tìm được máy hoặc Init máy mới lỗi): {e}"
            )
            return False

    # ================================================================
    # THỰC THI 1 NODE: when → data_mapping → retry → execute
    # ================================================================
    async def _execute_node(
        self,
        node: ActionExecutionNode,
        global_context: dict[str, Any],
        options: Any,
        blueprint: ParsedBlueprintDTO | None = None,
        is_init_node: bool = False,
    ) -> ActionResultDTO:
        """
        Chạy 1 ActionExecutionNode với đầy đủ:
        1. Kiểm tra điều kiện `when`
        2. Resolve `data_mapping` → tạo namespace `inputs` cho Action
        3. Retry tự động cho SYSTEM error (phân loại Transient Retry vs Re-Init vs Failover)
        4. Gắn `node.name` vào ActionResultDTO
        5. Đổ outputs vào `global_context["outputs"][node.name]`
        """

        # 1. Kiểm tra điều kiện when
        if node.when:
            try:
                should_run = ExpressionEvaluator.evaluate(node.when, global_context)
            except Exception as e:
                workflow.logger.error(
                    f"❌ Lỗi đánh giá điều kiện when cho '{node.name}': {e}"
                )
                return ActionResultDTO(
                    action_name=node.name,
                    action_id=node.action_id,
                    status="FAILED",
                    error_type="BUSINESS",
                    error_message=f"Lỗi cú pháp hoặc biến trong 'when': {e}",
                )
            if not should_run:
                workflow.logger.info(f"⏭️ SKIP '{node.name}' do when=False")
                return ActionResultDTO(
                    action_name=node.name,
                    action_id=node.action_id,
                    status="SKIPPED",
                )

        # 2. Resolve data_mapping → tạo inputs cho Action
        try:
            resolved_inputs = TemplateEngine.inject_variables(
                node.data_mapping, global_context
            )
        except Exception as e:
            workflow.logger.error(
                f"❌ Lỗi nội suy tham số data_mapping cho '{node.name}': {e}"
            )
            return ActionResultDTO(
                action_name=node.name,
                action_id=node.action_id,
                status="FAILED",
                error_type="BUSINESS",
                error_message=f"Lỗi tham số đầu vào: {e}",
            )

        # 3. Tạo context riêng cho Action (cách ly namespace, chia sẻ Session trong Workflow)
        action_context: dict[str, Any] = {
            "inputs": resolved_inputs,
            "_shared_session": True,
        }

        # 4. Apply options override: Cấp Node > Cấp Blueprint > Cấp Action
        action = node.parsed_action
        merged_opts = action.options.model_dump()
        if options:
            for k, v in options.model_dump().items():
                if v is not None and k in merged_opts:
                    merged_opts[k] = v
        if node.options:
            for k, v in node.options.model_dump().items():
                if v is not None and k in merged_opts:
                    merged_opts[k] = v
        if getattr(options, "dry_run", False):
            merged_opts["dry_run"] = True

        effective_options = ExecutionOptions(**merged_opts)
        action = dataclasses.replace(action, options=effective_options)

        # 5. Thực thi với retry cho SYSTEM error (ngân sách options.max_retries)
        max_retries = options.max_retries
        last_result: ActionResultDTO | None = None

        activity_timeout = timedelta(
            milliseconds=options.global_timeout_ms + 30_000
        )

        for attempt in range(max_retries + 1):
            if attempt > 0:
                workflow.logger.warning(
                    f"🔄 Retry {attempt}/{max_retries} cho '{node.name}' trên host '{self._current_host_id or 'default'}'"
                )

            browser_config = getattr(options, "browser_config", None)

            activity_kwargs: dict[str, Any] = {
                "args": [action, action_context, browser_config],
                "result_type": ActionResultDTO,
                "start_to_close_timeout": activity_timeout,
                "retry_policy": RetryPolicy(maximum_attempts=1),
            }
            if self._current_host_queue:
                activity_kwargs["task_queue"] = self._current_host_queue

            last_result = await workflow.execute_activity(
                "execute_action_activity",
                **activity_kwargs,
            )

            # SUCCESS hoặc BUSINESS error → KHÔNG retry kỹ thuật
            if last_result.status == "SUCCESS":
                break
            if last_result.error_type == "BUSINESS":
                break

            # SYSTEM error → Phân loại retry nếu còn quota VÀ chưa commit
            if (
                last_result.error_type == "SYSTEM"
                and attempt < max_retries
                and not last_result.has_crossed_commit_point
            ):
                err_code = last_result.error_code

                # 5.1. LỖI TẠM THỜI (Transient UI / Network) -> Thử lại chính action trên máy này luôn!
                if err_code in _TRANSIENT_UI_ERRORS:
                    workflow.logger.info(
                        f"⏱️ Lỗi tạm thời '{err_code}' tại '{node.name}'. Thử lại action..."
                    )
                    await workflow.sleep(timedelta(seconds=1))
                    continue

                # 5.2. LỖI SẬP MÔI TRƯỜNG (App/Browser crash) -> Re-Init lại app trên máy này!
                if err_code in _ENVIRONMENT_BREAKDOWN_ERRORS and not is_init_node and blueprint:
                    reinit_ok = await self._execute_init_nodes(
                        blueprint=blueprint,
                        global_context=global_context,
                    )
                    if reinit_ok:
                        continue  # Re-Init thành công -> Thử lại action dở dang trên máy này!

                    # 5.3. Re-Init trên máy này thất bại -> Thử Failover sang máy khác!
                    failover_ok = await self._handle_host_failover(
                        blueprint=blueprint,
                        global_context=global_context,
                    )
                    if failover_ok:
                        continue  # Đã chuyển sang máy mới & Init xong -> Thử lại action trên máy mới!

                    # Cả máy cũ và máy mới đều không cứu được -> Thoát loop
                    break

                # Lỗi System khác -> Thử lại action
                continue

            break  # Hết quota hoặc đã commit → dừng retry

        result = last_result

        # 6. Gắn tên node
        result = dataclasses.replace(result, action_name=node.name)

        # 7. Đổ outputs vào global_context
        if result.status == "SUCCESS" and result.outputs:
            global_context.setdefault("outputs", {})
            global_context["outputs"][node.name] = result.outputs

        return result

    # ================================================================
    # PHÂN LOẠI CHIẾN LƯỢC XỬ LÝ BUSINESS ERROR
    # ================================================================
    @staticmethod
    def _handle_business_error(
        node: ActionExecutionNode,
        result: ActionResultDTO,
        committed_history: list[tuple[ActionExecutionNode, ActionResultDTO]],
    ) -> str:
        """
        Trả về trạng thái tiếp theo dựa trên ErrorStrategy:
        - "FAILED"        → STOP (dừng ngay)
        - "IGNORE"        → Bỏ qua, tiếp tục
        - "NEED_ROLLBACK" → Cần chạy Saga Rollback
        """
        strategy = node.on_error.business_error

        if strategy == "STOP":
            return "FAILED"
        elif strategy == "IGNORE":
            return "IGNORE"
        elif strategy == "ROLLBACK":
            return "NEED_ROLLBACK"

        return "FAILED"

    # ================================================================
    # SAGA ROLLBACK: Quay ngược các action đã commit (CHỈ KHI BUSINESS ERROR)
    # ================================================================
    async def _saga_rollback(
        self,
        committed_history: list[tuple[ActionExecutionNode, ActionResultDTO]],
        global_context: dict[str, Any],
        options: Any,
        action_results: list[ActionResultDTO],
    ) -> bool:
        workflow.logger.info(
            f"🔙 Bắt đầu Saga Rollback ({len(committed_history)} nodes)"
        )

        for node, original_result in reversed(committed_history):
            match node.rollback_behavior:
                case "SKIP":
                    workflow.logger.info(
                        f"⏭️ SKIP rollback cho '{node.name}'"
                    )
                    continue

                case "FATAL_BARRIER":
                    workflow.logger.error(
                        f"🚫 FATAL_BARRIER tại '{node.name}'! "
                        f"Hành động này không thể hoàn tác. Rollback bị hủy."
                    )
                    return False

                case "COMPENSATE":
                    if not original_result.has_crossed_commit_point:
                        workflow.logger.info(
                            f"✨ '{node.name}' chưa commit → bỏ qua compensate"
                        )
                        continue

                    if node.compensation_node is None:
                        workflow.logger.warning(
                            f"⚠️ '{node.name}' cần compensate nhưng không có "
                            f"compensation_node! Bỏ qua."
                        )
                        continue

                    comp = node.compensation_node
                    try:
                        resolved_mapping = TemplateEngine.inject_variables(
                            comp.data_mapping, global_context
                        )
                    except Exception as e:
                        workflow.logger.error(
                            f"❌ Lỗi nội suy tham số compensate cho '{comp.name}': {e}"
                        )
                        return False

                    comp_context: dict[str, Any] = {"inputs": resolved_mapping}

                    activity_timeout = timedelta(
                        milliseconds=options.global_timeout_ms + 30_000
                    )

                    workflow.logger.info(
                        f"🧹 Chạy compensate '{comp.name}' cho '{node.name}' trên host '{self._current_host_id or 'default'}'"
                    )

                    browser_config = getattr(options, "browser_config", None)
                    activity_kwargs: dict[str, Any] = {
                        "args": [comp.parsed_action, comp_context, browser_config],
                        "result_type": ActionResultDTO,
                        "start_to_close_timeout": activity_timeout,
                        "retry_policy": RetryPolicy(maximum_attempts=2),
                    }
                    if self._current_host_queue:
                        activity_kwargs["task_queue"] = self._current_host_queue

                    comp_result = await workflow.execute_activity(
                        "execute_action_activity",
                        **activity_kwargs,
                    )

                    comp_result = dataclasses.replace(
                        comp_result,
                        action_name=f"compensate_{comp.name}",
                    )
                    action_results.append(comp_result)

                    if comp_result.status == "FAILED":
                        workflow.logger.error(
                            f"❌ Compensate '{comp.name}' thất bại: "
                            f"{comp_result.error_message}"
                        )
                        return False

                    workflow.logger.info(
                        f"✅ Compensate '{comp.name}' thành công"
                    )

        workflow.logger.info("🔙 Saga Rollback hoàn tất thành công")
        return True

    # ================================================================
    # FALLBACK: Chạy Blueprint dự phòng (CHỈ KHI SYSTEM ERROR HẾT RETRY)
    # ================================================================
    async def _run_fallback(
        self,
        fallback_blueprint_id: str,
        global_context: dict[str, Any],
        workflow_id: str,
    ) -> PlanResultDTO:
        workflow.logger.info(
            f"🔀 Chuyển sang Fallback Blueprint: {fallback_blueprint_id}"
        )

        fallback_blueprint: ParsedBlueprintDTO = await workflow.execute_activity(
            "compile_blueprint_activity",
            args=[fallback_blueprint_id],
            result_type=ParsedBlueprintDTO,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=2),
        )

        return await self._execute_blueprint(
            blueprint=fallback_blueprint,
            global_context=global_context,
            is_fallback=True,
            workflow_id=workflow_id,
        )
