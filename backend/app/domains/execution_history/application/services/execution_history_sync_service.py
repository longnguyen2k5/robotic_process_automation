from __future__ import annotations

import logging
from typing import Any

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    SyncWorkflowResultDTO,
)
from backend.app.domains.runner.application.dtos.plan_result_dto import (
    PlanResultDTO,
)
from backend.app.domains.execution_history.application.mappers.execution_history_mapper import (
    ExecutionHistoryMapper,
)
from backend.app.domains.execution_history.application.services.temporal_execution_fetcher import (
    TemporalExecutionFetcherService,
)
from backend.app.domains.execution_history.domain.interfaces.execution_history_repository_interface import (
    IExecutionHistoryRepository,
)
from backend.app.infrastructure.database.models import (
    PlanRunModel,
    WorkflowQuerySnapshotModel,
)
from temporalio.client import WorkflowExecutionStatus

logger = logging.getLogger(__name__)


class ExecutionHistorySyncService:
    """
    Service điều phối việc đồng bộ dữ liệu lịch sử thực thi giữa Temporal Workflow
    và Cơ sở dữ liệu PostgreSQL.
    """

    def __init__(
        self,
        fetcher: TemporalExecutionFetcherService,
        repository: IExecutionHistoryRepository,
        mapper: ExecutionHistoryMapper | None = None,
    ) -> None:
        self.fetcher = fetcher
        self.repository = repository
        self.mapper = mapper or ExecutionHistoryMapper()

    async def record_initial_dispatch(
        self,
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
        Ghi nhận bản ghi khởi tạo ban đầu (trạng thái RUNNING) vào cơ sở dữ liệu
        ngay sau khi workflow được kích hoạt thành công trên Temporal.
        """
        existing = self.repository.get_by_workflow_id(workflow_id)
        if existing:
            existing.status = "RUNNING"
            existing.blueprint_id = blueprint_id
            existing.run_name = run_name or existing.run_name
            existing.inputs = inputs or existing.inputs
            existing.triggered_by = triggered_by or existing.triggered_by
            if change_id:
                existing.change_id = change_id
            if schedule_id:
                existing.schedule_id = schedule_id
            if batch_id:
                existing.batch_id = batch_id
            return self.repository.save_plan_run(existing)

        initial_model = self.mapper.from_dispatch_to_initial_model(
            workflow_id=workflow_id,
            blueprint_id=blueprint_id,
            run_name=run_name,
            inputs=inputs,
            triggered_by=triggered_by,
            change_id=change_id,
            schedule_id=schedule_id,
            batch_id=batch_id,
        )
        saved_model = self.repository.save_plan_run(initial_model)
        logger.info(
            f"📝 Đã ghi nhận bản ghi khởi chạy cho workflow '{workflow_id}' "
            f"(Blueprint: {blueprint_id}, Status: RUNNING)"
        )
        return saved_model

    async def sync_progress_snapshot(
        self, workflow_id: str, plan_run_id: str | None = None
    ) -> WorkflowQuerySnapshotModel:
        """
        Gửi query tiến độ tới Workflow đang chạy và lưu snapshot vào cơ sở dữ liệu.
        Nếu đã có bản ghi PlanRunModel, cập nhật luôn trạng thái của PlanRun.
        """
        progress_dto = await self.fetcher.query_progress(workflow_id)

        # Tìm plan_run liên quan nếu chưa có id cụ thể
        plan_run = None
        if plan_run_id:
            plan_run = self.repository.get_by_id(plan_run_id)
        if not plan_run:
            plan_run = self.repository.get_by_workflow_id(workflow_id)

        actual_plan_run_id = plan_run.id if plan_run else plan_run_id

        snapshot_model = self.mapper.from_progress_dto_to_snapshot_model(
            progress=progress_dto,
            plan_run_id=actual_plan_run_id,
        )

        saved_snapshot = self.repository.save_query_snapshot(snapshot_model)

        # Cập nhật trạng thái cha nếu có
        progress_status = (
            progress_dto.get("status", "RUNNING")
            if isinstance(progress_dto, dict)
            else progress_dto.status
        )
        if plan_run:
            plan_run.status = progress_status
            self.repository.save_plan_run(plan_run)

        phase_val = (
            progress_dto.get("phase", "UNKNOWN")
            if isinstance(progress_dto, dict)
            else progress_dto.phase
        )
        pct_val = (
            progress_dto.get("progress_percent", 0.0)
            if isinstance(progress_dto, dict)
            else progress_dto.progress_percent
        )
        logger.info(
            f"📸 Đã lưu snapshot tiến độ cho workflow '{workflow_id}' "
            f"(Phase: {phase_val}, {pct_val}%)"
        )
        return saved_snapshot

    async def sync_final_execution(
        self,
        workflow_id: str,
        run_name: str | None = None,
        inputs: dict[str, Any] | None = None,
        triggered_by: str | None = None,
        change_id: str | None = None,
        schedule_id: str | None = None,
        batch_id: str | None = None,
    ) -> PlanRunModel:
        """
        Lấy kết quả cuối cùng PlanResultDTO từ Temporal khi hoàn tất
        và lưu toàn bộ cây thực thi vào cơ sở dữ liệu.
        Nếu workflow thất bại (Temporal raise WorkflowFailureError), tự động tạo PlanResultDTO FAILED.
        """
        existing_model = self.repository.get_by_workflow_id(workflow_id)

        try:
            plan_result = await self.fetcher.fetch_final_result(workflow_id)
        except Exception as e:
            logger.warning(
                f"⚠️ Workflow '{workflow_id}' kết thúc không thành công hoặc lỗi runtime: {e}"
            )
            desc = await self.fetcher.fetch_workflow_description(workflow_id)
            status_str = "FAILED"
            if desc.status == WorkflowExecutionStatus.TIMED_OUT:
                status_str = "TIMED_OUT"
            elif desc.status == WorkflowExecutionStatus.CANCELED:
                status_str = "CANCELLED"
            elif desc.status == WorkflowExecutionStatus.TERMINATED:
                status_str = "TERMINATED"

            error_msg = str(getattr(e, "cause", None) or e)

            # Lấy danh sách actions đã chạy từ runtime state nếu có thể
            actions: list[Any] = []
            try:
                state = await self.fetcher.query_runtime_state(workflow_id)
                if state.action_results:
                    actions = list(state.action_results)
                if state.error_message:
                    error_msg = state.error_message
            except Exception:
                if existing_model and existing_model.action_results:
                    actions = list(existing_model.action_results)

            duration_ms = 0.0
            if desc.close_time and desc.start_time:
                duration_ms = (desc.close_time - desc.start_time).total_seconds() * 1000
            elif existing_model and existing_model.total_duration_ms:
                duration_ms = existing_model.total_duration_ms

            plan_result = PlanResultDTO(
                workflow_id=workflow_id,
                blueprint_id=existing_model.blueprint_id if existing_model else "",
                status=status_str,  # type: ignore[arg-type]
                total_duration_ms=duration_ms,
                action_results=actions,
                error_message=error_msg,
            )

        plan_run_model = self.mapper.from_plan_result_to_model(
            plan_result=plan_result,
            run_name=run_name,
            inputs=inputs,
            triggered_by=triggered_by,
            existing_model=existing_model,
            change_id=change_id,
            schedule_id=schedule_id,
            batch_id=batch_id,
        )

        saved_model = self.repository.save_plan_run(plan_run_model)
        logger.info(
            f"💾 Đã lưu toàn bộ lịch sử thực thi cho workflow '{workflow_id}' "
            f"-> Status: {saved_model.status}, Actions: {len(saved_model.action_results)}"
        )
        return saved_model

    async def sync_workflow_auto(
        self,
        workflow_id: str,
        run_name: str | None = None,
        triggered_by: str | None = None,
    ) -> SyncWorkflowResultDTO:
        """
        Tự động phân loại trạng thái workflow từ Temporal:
        - Nếu đang RUNNING: Query snapshot tiến độ và lưu vào DB.
        - Nếu đã COMPLETED / FAILED / TERMINATED: Lưu toàn bộ kết quả chi tiết.
        """
        try:
            desc = await self.fetcher.fetch_workflow_description(workflow_id)

            if desc.status == WorkflowExecutionStatus.RUNNING:
                snapshot = await self.sync_progress_snapshot(workflow_id)
                return SyncWorkflowResultDTO(
                    success=True,
                    workflow_id=workflow_id,
                    status=snapshot.status or "RUNNING",
                    plan_run_id=snapshot.plan_run_id,
                    synced_actions_count=0,
                    is_live_snapshot=True,
                )
            else:
                plan_run = await self.sync_final_execution(
                    workflow_id=workflow_id,
                    run_name=run_name,
                    triggered_by=triggered_by,
                )
                return SyncWorkflowResultDTO(
                    success=True,
                    workflow_id=workflow_id,
                    status=plan_run.status,
                    plan_run_id=plan_run.id,
                    synced_actions_count=len(plan_run.action_results),
                    is_live_snapshot=False,
                )

        except Exception as e:
            logger.error(f"❌ Lỗi khi tự động đồng bộ workflow '{workflow_id}': {e}")
            return SyncWorkflowResultDTO(
                success=False,
                workflow_id=workflow_id,
                status="UNKNOWN",
                error_message=str(e),
            )

    async def sync_workflow_execution(
        self, request_dto: SyncWorkflowRequestDTO
    ) -> SyncWorkflowResultDTO:
        """
        Đồng bộ workflow theo SyncWorkflowRequestDTO với chế độ được chỉ định.
        """
        if request_dto.sync_mode == "LIVE_SNAPSHOT":
            try:
                snapshot = await self.sync_progress_snapshot(request_dto.workflow_id)
                return SyncWorkflowResultDTO(
                    success=True,
                    workflow_id=request_dto.workflow_id,
                    status=snapshot.status or "RUNNING",
                    plan_run_id=snapshot.plan_run_id,
                    synced_actions_count=0,
                    is_live_snapshot=True,
                )
            except Exception as e:
                return SyncWorkflowResultDTO(
                    success=False,
                    workflow_id=request_dto.workflow_id,
                    status="UNKNOWN",
                    error_message=str(e),
                )
        elif request_dto.sync_mode == "FINAL_RESULT":
            try:
                plan_run = await self.sync_final_execution(
                    workflow_id=request_dto.workflow_id,
                    run_name=request_dto.run_name,
                    triggered_by=request_dto.triggered_by,
                )
                return SyncWorkflowResultDTO(
                    success=True,
                    workflow_id=request_dto.workflow_id,
                    status=plan_run.status,
                    plan_run_id=plan_run.id,
                    synced_actions_count=len(plan_run.action_results),
                    is_live_snapshot=False,
                )
            except Exception as e:
                return SyncWorkflowResultDTO(
                    success=False,
                    workflow_id=request_dto.workflow_id,
                    status="UNKNOWN",
                    error_message=str(e),
                )
        else:
            return await self.sync_workflow_auto(
                workflow_id=request_dto.workflow_id,
                run_name=request_dto.run_name,
                triggered_by=request_dto.triggered_by,
            )

