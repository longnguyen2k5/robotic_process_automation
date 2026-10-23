import asyncio
import dataclasses
from pathlib import Path
import tempfile
import time
from typing import Any, Callable, Literal

from temporalio import activity

from backend.app.domains.compiler.application.compiler_service import RPACompiler
from backend.app.domains.compiler.application.dtos.parsed_action import ParsedActionDTO
from backend.app.domains.compiler.application.dtos.parsed_step import ParsedStepDTO
from backend.app.domains.compiler.application.expression_evaluator import (
    ExpressionEvaluator,
)
from backend.app.domains.compiler.domain.schemas.blueprint import (
    ExecutionOptions,
)
from backend.app.domains.execution.application.services.step_orchestrator import (
    StepOrchestrator,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_executor import (
    PlaywrightExecutor,
)
from backend.app.domains.execution.infrastructure.windows_desktop.desktop_executor import (
    DesktopExecutor,
)
from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)
from backend.app.domains.runner.application.dtos.step_result_dto import (
    StepIterationResultDTO,
    StepResultDTO,
)
from backend.app.infrastructure.storage.base_storage import BaseStorageService


class ActionActivities:
    """Activity thực thi Action của Temporal Runner.

    Điều phối thực thi các bước của Action thông qua StepOrchestrator (đa nền tảng Desktop + Web).
    - Zero Defaults: Không tự tạo page hay gán scope mặc định. Mọi scope do step khởi tạo quản lý.
    - Video Recording: Quay video toàn màn hình desktop theo chính sách record_video (always / retain-on-failure).
    - Thu hồi tài nguyên: Dọn dẹp session (cửa sổ desktop, CDP browsers) qua orchestrator.cleanup_session() trong khối finally.
    """

    def __init__(
        self,
        storage_service: BaseStorageService,
        compiler: RPACompiler | None = None,
        orchestrator_factory: Callable[[], StepOrchestrator] | None = None,
    ):
        self.storage = storage_service
        self.compiler = compiler or RPACompiler()
        self._orchestrator_factory = orchestrator_factory
        self._sessions: dict[str, StepOrchestrator] = {}

    def _get_or_create_orchestrator(self, run_id: str) -> StepOrchestrator:
        if run_id not in self._sessions:
            if self._orchestrator_factory:
                self._sessions[run_id] = self._orchestrator_factory()
            else:
                self._sessions[run_id] = StepOrchestrator(
                    web_executor=PlaywrightExecutor(storage_service=self.storage),
                    desktop_executor=DesktopExecutor(storage_service=self.storage),
                )
        return self._sessions[run_id]

    @activity.defn(name="execute_action_activity")
    async def execute_action_activity(
        self,
        action: ParsedActionDTO,
        global_context: dict[str, Any],
        browser_config: dict[str, Any] | None = None,
    ) -> ActionResultDTO:
        info = activity.info()
        workflow_id = info.workflow_id
        run_id = info.workflow_run_id
        activity.logger.info(
            f"🚀 Bắt đầu Action '{action.action_id}' của Run '{run_id}'"
        )
        local_context = global_context.copy()
        step_results: list[StepResultDTO] = []
        action_status: Literal["SUCCESS", "FAILED"] = "SUCCESS"
        error_type: Literal["BUSINESS", "SYSTEM"] | None = None
        error_code: str | None = None
        error_message: str | None = None
        has_crossed_commit_point: bool = False
        screenshot_url: str | None = None
        video_url: str | None = None
        total_duration_ms: float = 0.0
        safe_action_id = action.action_id.replace("/", "_").replace("\\", "_")

        with tempfile.TemporaryDirectory() as temp_dir:
            workspace_path = Path(temp_dir)

            # Kiểm tra xem Action này có đang chạy trong một Workflow chia sẻ Session không
            is_shared_session = bool(global_context.get("_shared_session"))
            if is_shared_session:
                orchestrator = self._get_or_create_orchestrator(run_id)
            elif self._orchestrator_factory:
                orchestrator = self._orchestrator_factory()
            else:
                orchestrator = StepOrchestrator(
                    web_executor=PlaywrightExecutor(storage_service=self.storage),
                    desktop_executor=DesktopExecutor(storage_service=self.storage),
                )

            # 1. Kích hoạt quay video màn hình nếu chính sách yêu cầu
            record_video_policy = action.options.record_video
            if record_video_policy in ("always", "retain-on-failure"):
                video_local_path = workspace_path / f"video_{safe_action_id}.mp4"
                try:
                    orchestrator.start_recording(output_path=video_local_path, fps=10)
                except Exception as e:
                    activity.logger.warning(
                        f"⚠️ Không thể khởi động video recording cho Action '{action.action_id}': {e}"
                    )

            try:
                # Interceptors: Nếu có, thực thi trước các bước chính
                if action.interceptors:
                    for interceptor in action.interceptors:
                        interceptor_step = self.compiler.compile_step(
                            interceptor, local_context
                        )
                        await orchestrator.execute_step(interceptor_step)

                # ---------------------------------------------------
                # KHỐI LOGIC LÕI: Vòng lặp thực thi từng Step
                # ---------------------------------------------------
                for step_idx, step in enumerate(action.steps):
                    step_result = await self._process_parsed_step(
                        context=local_context,
                        step=step,
                        orchestrator=orchestrator,
                        options=action.options,
                    )
                    step_results.append(step_result)
                    total_duration_ms += step_result.duration_ms

                    # Cập nhật cờ commit point
                    if step.is_commit and step_result.status == "SUCCESS":
                        has_crossed_commit_point = True

                    # Nếu step FAILED → dừng Action, phân loại lỗi
                    if step_result.status == "FAILED":
                        action_status = "FAILED"
                        if step_result.error_code == "BUSINESS_OVERRIDE":
                            error_type = "BUSINESS"
                        else:
                            error_type = "SYSTEM"

                        error_code = step_result.error_code
                        error_message = step_result.error_message
                        break  # Dừng ngay, không chạy step tiếp

                    # DRY-RUN: Ngắt vòng lặp ngay khi chạm tới is_commit
                    if (
                        step_result.status == "SKIPPED"
                        and step_result.error_message == "DRY-RUN tại điểm chốt sổ"
                    ):
                        activity.logger.info(
                            "DRY-RUN reached is_commit point. Stopping subsequent steps."
                        )
                        if action.mock_outputs:
                            local_context.update(action.mock_outputs)

                        # Ghi nhận các bước còn lại là SKIPPED
                        for rem_step in action.steps[step_idx + 1 :]:
                            rem_step_id = rem_step.raw_step_dict.get(
                                "id", f"step_{rem_step.step_order}"
                            )
                            step_results.append(
                                StepResultDTO(
                                    step_order=rem_step.step_order,
                                    step_id=rem_step_id,
                                    status="SKIPPED",
                                    duration_ms=0.0,
                                    error_message="Bỏ qua do DRY-RUN (sau điểm chốt sổ)",
                                )
                            )
                        break

                    # Delay giữa các step (nếu có cấu hình)
                    if action.options.step_delay_ms > 0:
                        await asyncio.sleep(action.options.step_delay_ms / 1000.0)

                # ---------------------------------------------------
                # ASSERTIONS: Tòa án cuối cùng của Action
                # ---------------------------------------------------
                if action_status == "SUCCESS" and action.assertions:
                    for assertion in action.assertions:
                        is_passed = ExpressionEvaluator.evaluate(
                            assertion.that, local_context
                        )
                        if not is_passed:
                            action_status = "FAILED"
                            error_type = "BUSINESS"
                            error_code = "ASSERTION_FAILED"
                            error_message = (
                                assertion.fail_msg
                                or f"Assertion thất bại: {assertion.that}"
                            )
                            break

                # ---------------------------------------------------
                # SCREENSHOT: Chụp ảnh theo cấu hình screenshot_level
                # ---------------------------------------------------
                should_screenshot = (
                    action.options.screenshot_level == "on_action_end"
                    or (
                        action.options.screenshot_level == "on_fail"
                        and action_status == "FAILED"
                    )
                )
                if should_screenshot:
                    tag = "failed" if action_status == "FAILED" else "end"
                    timestamp = int(time.time() * 1000)
                    file_name = f"{timestamp}_action_{safe_action_id}_{tag}.png"
                    local_screenshot_path = (
                        workspace_path / "screenshots" / file_name
                    )
                    try:
                        await orchestrator.capture_screenshot(local_screenshot_path)
                        rel_path = (
                            f"{workflow_id}/{run_id}/{action.action_id}/{file_name}"
                        )
                        screenshot_url = await self.storage.upload_file(
                            category="audit",
                            relative_path=rel_path,
                            content_or_file=local_screenshot_path,
                        )
                    except Exception as e:
                        activity.logger.warning(
                            f"⚠️ Lỗi khi chụp hoặc upload screenshot audit: {e}"
                        )

            except Exception as e:
                if action_status != "FAILED":
                    action_status = "FAILED"
                    error_type = "SYSTEM"
                    error_code = "UNHANDLED_EXCEPTION"
                    error_message = f"Lỗi hệ thống: {e!s}"
                activity.logger.error(
                    f"❌ Lỗi không lường trước trong Action "
                    f"'{action.action_id}': {e!s}"
                )

            finally:
                # ---------------------------------------------------
                # DỌN DẸP & LƯU VIDEO RECORDING
                # ---------------------------------------------------
                try:
                    if orchestrator.is_recording:
                        should_save_video = (
                            record_video_policy == "always"
                            or (
                                record_video_policy == "retain-on-failure"
                                and action_status == "FAILED"
                            )
                        )
                        saved_video_path = orchestrator.stop_recording(
                            save=should_save_video
                        )
                        if (
                            should_save_video
                            and saved_video_path
                            and saved_video_path.exists()
                        ):
                            video_ext = saved_video_path.suffix.lower() or ".mp4"
                            video_rel_path = (
                                f"{workflow_id}/{run_id}/{action.action_id}/video_{safe_action_id}{video_ext}"
                            )
                            video_url = await self.storage.upload_file(
                                category="audit",
                                relative_path=video_rel_path,
                                content_or_file=saved_video_path,
                            )
                except Exception as e:
                    activity.logger.warning(
                        f"⚠️ Lỗi khi kết xuất hoặc upload video recording: {e}"
                    )

                # Thu hồi tài nguyên nếu Action chạy độc lập (không chia sẻ Session trong Workflow)
                if not is_shared_session:
                    try:
                        await orchestrator.cleanup_session()
                    except Exception as e:
                        activity.logger.warning(
                            f"⚠️ Lỗi khi dọn dẹp tài nguyên session trong orchestrator: {e}"
                        )

        # ---------------------------------------------------
        # THU THẬP OUTPUTS: Lấy các biến đã khai báo trong outputs
        # ---------------------------------------------------
        collected_outputs: dict[str, Any] = {}
        if action_status == "SUCCESS" and action.outputs:
            for output_key in action.outputs:
                if output_key in local_context:
                    collected_outputs[output_key] = local_context[output_key]

        activity.logger.info(
            f"{'✅' if action_status == 'SUCCESS' else '❌'} "
            f"Kết thúc Action '{action.action_id}' → {action_status} "
            f"({total_duration_ms:.0f}ms)"
        )

        return ActionResultDTO(
            action_name=action.action_id,
            action_id=action.action_id,
            status=action_status,
            error_type=error_type,
            error_code=error_code,
            error_message=error_message,
            outputs=collected_outputs,
            has_crossed_commit_point=has_crossed_commit_point,
            duration_ms=total_duration_ms,
            step_results=step_results,
            screenshot_url=screenshot_url,
            video_url=video_url,
        )

    @activity.defn(name="cleanup_session_activity")
    async def cleanup_session_activity(self) -> None:
        """Thu hồi tài nguyên session (đóng trình duyệt, cửa sổ desktop) khi Workflow kết thúc."""
        info = activity.info()
        run_id = info.workflow_run_id
        orchestrator = self._sessions.pop(run_id, None)
        if orchestrator:
            try:
                await orchestrator.cleanup_session()
                activity.logger.info(
                    f"🧹 Đã thu hồi sạch sẽ session '{run_id}' khi Workflow kết thúc."
                )
            except Exception as e:
                activity.logger.warning(
                    f"⚠️ Lỗi khi dọn dẹp tài nguyên session '{run_id}': {e}"
                )

    async def _process_parsed_step(
        self,
        context: dict,
        step: ParsedStepDTO,
        orchestrator: StepOrchestrator,
        options: ExecutionOptions,
    ) -> StepResultDTO:
        step_id = step.raw_step_dict.get("id", f"step_{step.step_order}")

        # 1. Check điều kiện when & dry-run
        if step.when and not ExpressionEvaluator.evaluate(step.when, context):
            return StepResultDTO(
                step_order=step.step_order,
                step_id=step_id,
                status="SKIPPED",
                error_message="Bỏ qua do 'when'",
            )

        if options.dry_run and step.is_commit:
            return StepResultDTO(
                step_order=step.step_order,
                step_id=step_id,
                status="SKIPPED",
                error_message="DRY-RUN tại điểm chốt sổ",
            )

        # ==========================================
        # PHẦN 1: THỰC THI (MICRO) VÀ GOM NHÓM
        # ==========================================
        iterations: list[StepIterationResultDTO] = []
        total_duration: float = 0.0
        final_assigned_data = None

        if step.loop:
            loop_items = ExpressionEvaluator.resolve_loop_expression(
                step.loop, context
            )
            assign_accum = []

            for loop_index, loop_item in enumerate(loop_items):
                item_var = getattr(
                    step.loop_control,
                    "loop_var",
                    getattr(step.loop_control, "item_var", "item"),
                )
                index_var = step.loop_control.index_var
                result_var = step.loop_control.result_var

                context[item_var] = loop_item
                context[index_var] = loop_index
                context[result_var] = None

                try:
                    res = await self._execute_physical_iteration(
                        step=step,
                        current_context=context,
                        orchestrator=orchestrator,
                        loop_index=loop_index,
                        loop_item_repr=str(loop_item)[:50],
                    )
                    iterations.append(res)
                    total_duration += res.duration_ms

                    if res.status == "SUCCESS" and step.assign_to:
                        assign_accum.append(res.extracted_data)

                    context[result_var] = res.extracted_data

                    if (
                        step.loop_control.until
                        and ExpressionEvaluator.evaluate(
                            step.loop_control.until, context
                        )
                    ):
                        break
                    if res.status == "FAILED" and step.failed_when is None:
                        break
                    if (
                        step.loop_control.delay > 0
                        and loop_index < len(loop_items) - 1
                    ):
                        await asyncio.sleep(step.loop_control.delay / 1000.0)
                finally:
                    context.pop(item_var, None)
                    context.pop(index_var, None)
                    context.pop(result_var, None)

            if assign_accum and all(isinstance(x, str) for x in assign_accum):
                final_assigned_data = "\n".join(assign_accum)
            elif assign_accum and all(isinstance(x, dict) and "content" in x for x in assign_accum):
                final_assigned_data = "\n".join(str(x["content"]) for x in assign_accum)
            else:
                final_assigned_data = assign_accum

        else:
            # TRƯỜNG HỢP KHÔNG LẶP
            res = await self._execute_physical_iteration(
                step=step,
                current_context=context,
                orchestrator=orchestrator,
                loop_index=0,
                loop_item_repr="single",
            )
            iterations.append(res)
            total_duration += res.duration_ms

            if res.status == "SUCCESS":
                final_assigned_data = res.extracted_data

        # ==========================================
        # PHẦN 2: ĐÚC BẢN NHÁP (DRAFT DTO) & GÁN VÀO CONTEXT
        # ==========================================
        is_all_success = all(it.status == "SUCCESS" for it in iterations)
        draft_status = "SUCCESS" if is_all_success else "FAILED"

        first_failed_iter = next(
            (it for it in iterations if it.status == "FAILED"), None
        )
        iter_err_code = (
            first_failed_iter.error_code if first_failed_iter else None
        )
        iter_err_msg = (
            first_failed_iter.error_message if first_failed_iter else None
        )

        draft_result = StepResultDTO(
            step_order=step.step_order,
            step_id=step_id,
            status=draft_status,
            duration_ms=total_duration,
            iterations=iterations if step.loop else None,
            assigned_data=final_assigned_data,
            error_code=None if is_all_success else (iter_err_code or "PHYSICAL_ERROR"),
            error_message=None
            if is_all_success
            else (iter_err_msg or "Có lỗi ở tầng vật lý"),
        )

        # XẢ DỮ LIỆU NHÁP VÀO CONTEXT (Để failed_when nhìn thấy)
        if step.assign_to:
            context[step.assign_to] = final_assigned_data
        if step.register_with:
            context[step.register_with] = dataclasses.asdict(draft_result)

        # ==========================================
        # PHẦN 3: TÒA ÁN MACRO (FAILED_WHEN) VÀ XUẤT XƯỞNG
        # ==========================================
        final_result = draft_result

        if step.failed_when is not None:
            is_macro_failed = ExpressionEvaluator.evaluate(
                step.failed_when, context
            )

            if is_macro_failed:
                final_result = dataclasses.replace(
                    draft_result,
                    status="FAILED",
                    error_code="BUSINESS_OVERRIDE",
                    error_message=f"Vi phạm logic failed_when: {step.failed_when}",
                )
            else:
                final_result = dataclasses.replace(
                    draft_result,
                    status="SUCCESS",
                    error_code=None,
                    error_message=None,
                )

            if step.register_with:
                context[step.register_with] = dataclasses.asdict(final_result)

        return final_result

    async def _execute_physical_iteration(
        self,
        step: ParsedStepDTO,
        current_context: dict,
        orchestrator: StepOrchestrator,
        loop_index: int | None,
        loop_item_repr: str | None,
    ) -> StepIterationResultDTO:
        executable_step = self.compiler.compile_step(step, current_context)
        raw_result = await orchestrator.execute_step(executable_step)

        return StepIterationResultDTO(
            loop_index=loop_index,
            loop_item_repr=loop_item_repr,
            status=raw_result.status,
            duration_ms=raw_result.duration_ms,
            error_code=raw_result.error_code,
            error_message=raw_result.error_message,
            extracted_data=raw_result.extracted_data,
        )
