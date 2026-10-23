from __future__ import annotations

import datetime
from typing import Any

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
from backend.app.domains.runner.application.dtos.step_result_dto import (
    StepIterationResultDTO,
    StepResultDTO,
)
from backend.app.infrastructure.database.models import (
    ActionResultModel,
    PlanRunModel,
    StepIterationResultModel,
    StepResultModel,
    WorkflowQuerySnapshotModel,
)


class ExecutionHistoryMapper:
    """
    Mapper chịu trách nhiệm chuyển đổi 2 chiều giữa:
    - Runner DTOs / Query DTOs (PlanResultDTO, ActionResultDTO, StepResultDTO, WorkflowProgressDTO...)
    - Database SQLAlchemy Models (PlanRunModel, ActionResultModel, StepResultModel, WorkflowQuerySnapshotModel...)
    """

    @staticmethod
    def from_dispatch_to_initial_model(
        workflow_id: str,
        blueprint_id: str,
        run_name: str | None = None,
        inputs: dict[str, Any] | None = None,
        triggered_by: str | None = None,
        change_id: str | None = None,
        schedule_id: str | None = None,
        batch_id: str | None = None,
    ) -> PlanRunModel:
        """
        Khởi tạo một bản ghi PlanRunModel ở trạng thái RUNNING ngay khi dispatch workflow thành công.
        """
        return PlanRunModel(
            workflow_id=workflow_id,
            blueprint_id=blueprint_id,
            run_name=run_name,
            status="RUNNING",
            inputs=inputs or {},
            triggered_by=triggered_by,
            change_id=change_id,
            schedule_id=schedule_id,
            batch_id=batch_id,
            started_at=datetime.datetime.now(datetime.timezone.utc),
        )

    @staticmethod
    def from_plan_result_to_model(
        plan_result: PlanResultDTO | dict[str, Any],
        run_name: str | None = None,
        inputs: dict[str, Any] | None = None,
        triggered_by: str | None = None,
        existing_model: PlanRunModel | None = None,
        change_id: str | None = None,
        schedule_id: str | None = None,
        batch_id: str | None = None,
    ) -> PlanRunModel:
        """
        Chuyển đổi PlanResultDTO hoặc dict thành PlanRunModel kèm toàn bộ cây quan hệ con (ActionResultModel, StepResultModel).
        Nếu truyền existing_model, sẽ cập nhật trực tiếp lên model đó.
        """
        is_dict = isinstance(plan_result, dict)
        workflow_id = plan_result.get("workflow_id", "") if is_dict else plan_result.workflow_id
        blueprint_id = plan_result.get("blueprint_id", "") if is_dict else plan_result.blueprint_id
        status_val = plan_result.get("status", "UNKNOWN") if is_dict else plan_result.status
        failed_action_id = plan_result.get("failed_action_id") if is_dict else plan_result.failed_action_id
        error_message = plan_result.get("error_message") if is_dict else plan_result.error_message
        final_context = plan_result.get("final_context", {}) if is_dict else (plan_result.final_context or {})
        total_duration_ms = plan_result.get("total_duration_ms", 0.0) if is_dict else plan_result.total_duration_ms
        raw_action_results = plan_result.get("action_results", []) if is_dict else (plan_result.action_results or [])

        model = existing_model or PlanRunModel(
            workflow_id=workflow_id,
            blueprint_id=blueprint_id,
        )

        model.workflow_id = workflow_id
        model.blueprint_id = blueprint_id
        model.status = status_val
        model.failed_action_id = failed_action_id
        model.error_message = error_message
        model.final_context = final_context
        model.total_duration_ms = total_duration_ms
        model.ended_at = datetime.datetime.now(datetime.timezone.utc)

        if run_name is not None:
            model.run_name = run_name
        if inputs is not None:
            model.inputs = inputs
        if triggered_by is not None:
            model.triggered_by = triggered_by
        if change_id is not None:
            model.change_id = change_id
        if schedule_id is not None:
            model.schedule_id = schedule_id
        if batch_id is not None:
            model.batch_id = batch_id

        if "FALLBACK" in str(status_val):
            model.is_fallback = True

        # Xóa các action_results cũ nếu cập nhật model đã có
        model.action_results.clear()

        for order_idx, raw_action in enumerate(raw_action_results):
            act_dict = isinstance(raw_action, dict)
            act_name = raw_action.get("action_name", "") if act_dict else getattr(raw_action, "action_name", "")
            act_id = raw_action.get("action_id", "") if act_dict else getattr(raw_action, "action_id", "")
            act_status = raw_action.get("status", "UNKNOWN") if act_dict else getattr(raw_action, "status", "UNKNOWN")
            act_err_type = raw_action.get("error_type") if act_dict else getattr(raw_action, "error_type", None)
            act_err_code = raw_action.get("error_code") if act_dict else getattr(raw_action, "error_code", None)
            act_err_msg = raw_action.get("error_message") if act_dict else getattr(raw_action, "error_message", None)
            act_outputs = raw_action.get("outputs", {}) if act_dict else getattr(raw_action, "outputs", {})
            act_crossed_commit = raw_action.get("has_crossed_commit_point", False) if act_dict else getattr(raw_action, "has_crossed_commit_point", False)
            act_duration = raw_action.get("duration_ms", 0.0) if act_dict else getattr(raw_action, "duration_ms", 0.0)
            act_screenshot = raw_action.get("screenshot_url") if act_dict else getattr(raw_action, "screenshot_url", None)
            act_video = raw_action.get("video_url") if act_dict else getattr(raw_action, "video_url", None)
            raw_step_results = raw_action.get("step_results", []) if act_dict else getattr(raw_action, "step_results", [])

            action_model = ActionResultModel(
                action_name=act_name,
                action_id=act_id,
                execution_order=order_idx,
                status=act_status,
                error_type=act_err_type,
                error_code=act_err_code,
                error_message=act_err_msg,
                outputs=act_outputs,
                has_crossed_commit_point=act_crossed_commit,
                duration_ms=act_duration,
                screenshot_url=act_screenshot,
                video_url=act_video,
            )

            for step_item in (raw_step_results or []):
                st_dict = isinstance(step_item, dict)
                st_order = step_item.get("step_order", 0) if st_dict else getattr(step_item, "step_order", 0)
                st_id = step_item.get("step_id", "") if st_dict else getattr(step_item, "step_id", "")
                st_status = step_item.get("status", "UNKNOWN") if st_dict else getattr(step_item, "status", "UNKNOWN")
                st_duration = step_item.get("duration_ms", 0.0) if st_dict else getattr(step_item, "duration_ms", 0.0)
                st_assigned = step_item.get("assigned_data") if st_dict else getattr(step_item, "assigned_data", None)
                st_err_code = step_item.get("error_code") if st_dict else getattr(step_item, "error_code", None)
                st_err_msg = step_item.get("error_message") if st_dict else getattr(step_item, "error_message", None)
                raw_iterations = step_item.get("iterations") if st_dict else getattr(step_item, "iterations", None)

                step_model = StepResultModel(
                    step_order=st_order,
                    step_id=st_id,
                    status=st_status,
                    duration_ms=st_duration,
                    assigned_data=st_assigned,
                    error_code=st_err_code,
                    error_message=st_err_msg,
                )

                if raw_iterations:
                    for iter_item in raw_iterations:
                        it_dict = isinstance(iter_item, dict)
                        it_loop_idx = iter_item.get("loop_index", 0) if it_dict else getattr(iter_item, "loop_index", 0)
                        it_repr = iter_item.get("loop_item_repr", "") if it_dict else getattr(iter_item, "loop_item_repr", "")
                        it_status = iter_item.get("status", "UNKNOWN") if it_dict else getattr(iter_item, "status", "UNKNOWN")
                        it_dur = iter_item.get("duration_ms", 0.0) if it_dict else getattr(iter_item, "duration_ms", 0.0)
                        it_err_code = iter_item.get("error_code") if it_dict else getattr(iter_item, "error_code", None)
                        it_err_msg = iter_item.get("error_message") if it_dict else getattr(iter_item, "error_message", None)
                        it_extracted = iter_item.get("extracted_data") if it_dict else getattr(iter_item, "extracted_data", None)

                        iter_model = StepIterationResultModel(
                            loop_index=it_loop_idx,
                            loop_item_repr=it_repr,
                            status=it_status,
                            duration_ms=it_dur,
                            error_code=it_err_code,
                            error_message=it_err_msg,
                            extracted_data=it_extracted,
                        )
                        step_model.iterations.append(iter_model)

                action_model.step_results.append(step_model)

            model.action_results.append(action_model)

        return model

    @staticmethod
    def from_progress_dto_to_snapshot_model(
        progress: WorkflowProgressDTO | dict[str, Any],
        plan_run_id: str | None = None,
        raw_payload: dict[str, Any] | None = None,
    ) -> WorkflowQuerySnapshotModel:
        """Chuyển đổi WorkflowProgressDTO hoặc dict thành WorkflowQuerySnapshotModel."""
        is_dict = isinstance(progress, dict)
        phase = progress.get("phase", "UNKNOWN") if is_dict else getattr(progress, "phase", "UNKNOWN")
        completed_nodes = progress.get("completed_nodes_count", 0) if is_dict else getattr(progress, "completed_nodes_count", 0)
        total_nodes = progress.get("total_nodes_count", 0) if is_dict else getattr(progress, "total_nodes_count", 0)
        elapsed_duration_ms = progress.get("elapsed_duration_ms", 0.0) if is_dict else getattr(progress, "elapsed_duration_ms", 0.0)
        error_message = progress.get("error_message") if is_dict else getattr(progress, "error_message", None)
        workflow_id = progress.get("workflow_id", "") if is_dict else getattr(progress, "workflow_id", "")
        status_val = progress.get("status", "RUNNING") if is_dict else getattr(progress, "status", "RUNNING")
        current_node_name = progress.get("current_node_name") if is_dict else getattr(progress, "current_node_name", None)
        progress_percent = progress.get("progress_percent", 0.0) if is_dict else getattr(progress, "progress_percent", 0.0)

        payload = raw_payload or {
            "phase": phase,
            "completed_nodes": completed_nodes,
            "total_nodes": total_nodes,
            "elapsed_ms": elapsed_duration_ms,
            "error_message": error_message,
        }

        return WorkflowQuerySnapshotModel(
            workflow_id=workflow_id,
            plan_run_id=plan_run_id,
            query_type="get_progress",
            status=status_val,
            current_node_name=current_node_name,
            progress_percent=progress_percent,
            context_snapshot=None,
            payload=payload,
            queried_at=datetime.datetime.now(datetime.timezone.utc),
        )

    @staticmethod
    def from_runtime_state_to_snapshot_model(
        state: WorkflowRuntimeStateDTO | dict[str, Any],
        plan_run_id: str | None = None,
        raw_payload: dict[str, Any] | None = None,
    ) -> WorkflowQuerySnapshotModel:
        """Chuyển đổi WorkflowRuntimeStateDTO hoặc dict thành WorkflowQuerySnapshotModel."""
        is_dict = isinstance(state, dict)
        action_results_list = state.get("action_results", []) if is_dict else getattr(state, "action_results", [])
        phase = state.get("phase", "UNKNOWN") if is_dict else getattr(state, "phase", "UNKNOWN")
        completed_nodes = state.get("completed_nodes_count", 0) if is_dict else getattr(state, "completed_nodes_count", 0)
        total_nodes = state.get("total_nodes_count", 0) if is_dict else getattr(state, "total_nodes_count", 0)
        error_message = state.get("error_message") if is_dict else getattr(state, "error_message", None)
        workflow_id = state.get("workflow_id", "") if is_dict else getattr(state, "workflow_id", "")
        status_val = state.get("status", "UNKNOWN") if is_dict else getattr(state, "status", "UNKNOWN")
        current_node_name = state.get("current_node_name") if is_dict else getattr(state, "current_node_name", None)
        progress_percent = state.get("progress_percent", 0.0) if is_dict else getattr(state, "progress_percent", 0.0)
        context_snapshot = state.get("context_snapshot") if is_dict else getattr(state, "context_snapshot", None)

        payload = raw_payload or {
            "phase": phase,
            "completed_nodes": completed_nodes,
            "total_nodes": total_nodes,
            "action_count": len(action_results_list or []),
            "error_message": error_message,
        }

        return WorkflowQuerySnapshotModel(
            workflow_id=workflow_id,
            plan_run_id=plan_run_id,
            query_type="get_runtime_state",
            status=status_val,
            current_node_name=current_node_name,
            progress_percent=progress_percent,
            context_snapshot=context_snapshot,
            payload=payload,
            queried_at=datetime.datetime.now(datetime.timezone.utc),
        )

    @staticmethod
    def to_plan_result_dto(plan_run: PlanRunModel) -> PlanResultDTO:
        """Chuyển đổi PlanRunModel từ Database thành PlanResultDTO."""
        action_results_dtos: list[ActionResultDTO] = []

        for action_model in plan_run.action_results:
            step_dtos: list[StepResultDTO] = []
            for step_model in action_model.step_results:
                iter_dtos: list[StepIterationResultDTO] | None = None
                if step_model.iterations:
                    iter_dtos = [
                        StepIterationResultDTO(
                            loop_index=iter_m.loop_index,
                            loop_item_repr=iter_m.loop_item_repr,
                            status=iter_m.status,  # type: ignore
                            duration_ms=iter_m.duration_ms,
                            error_code=iter_m.error_code,
                            error_message=iter_m.error_message,
                            extracted_data=iter_m.extracted_data,
                        )
                        for iter_m in step_model.iterations
                    ]

                step_dtos.append(
                    StepResultDTO(
                        step_order=step_model.step_order,
                        step_id=step_model.step_id,
                        status=step_model.status,  # type: ignore
                        duration_ms=step_model.duration_ms,
                        iterations=iter_dtos,
                        assigned_data=step_model.assigned_data,
                        error_code=step_model.error_code,
                        error_message=step_model.error_message,
                    )
                )

            action_results_dtos.append(
                ActionResultDTO(
                    action_name=action_model.action_name,
                    action_id=action_model.action_id,
                    status=action_model.status,  # type: ignore
                    error_type=action_model.error_type,  # type: ignore
                    error_code=action_model.error_code,
                    error_message=action_model.error_message,
                    outputs=action_model.outputs or {},
                    has_crossed_commit_point=action_model.has_crossed_commit_point,
                    duration_ms=action_model.duration_ms,
                    step_results=step_dtos,
                    screenshot_url=action_model.screenshot_url,
                    video_url=action_model.video_url,
                )
            )

        return PlanResultDTO(
            blueprint_id=plan_run.blueprint_id,
            workflow_id=plan_run.workflow_id,
            status=plan_run.status,  # type: ignore
            failed_action_id=plan_run.failed_action_id,
            error_message=plan_run.error_message,
            final_context=plan_run.final_context or {},
            total_duration_ms=plan_run.total_duration_ms,
            action_results=action_results_dtos,
        )
