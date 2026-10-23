from __future__ import annotations

import datetime
from typing import Any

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
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload


class PlanRunRepository:
    """
    Repository cung cấp các thao tác CRUD và chuyển đổi giữa DTOs runner
    với SQLAlchemy database models.
    """

    def __init__(self, db: Session):
        self.db = db

    # =========================================================================
    # 1. GHI VẾT KHI BẮT ĐẦU HOẶC TRUY VẤN TIẾN ĐỘ (workflow.query)
    # =========================================================================
    def create_or_init_run(
        self,
        workflow_id: str,
        blueprint_id: str,
        run_name: str | None = None,
        inputs: dict[str, Any] | None = None,
        triggered_by: str | None = None,
    ) -> PlanRunModel:
        """Tạo bản ghi ban đầu khi workflow bắt đầu khởi chạy (Status: RUNNING)"""
        existing = self.get_by_workflow_id(workflow_id)
        if existing:
            existing.status = "RUNNING"
            existing.blueprint_id = blueprint_id
            existing.run_name = run_name or existing.run_name
            existing.inputs = inputs or existing.inputs
            existing.triggered_by = triggered_by or existing.triggered_by
            self.db.commit()
            self.db.refresh(existing)
            return existing

        plan_run = PlanRunModel(
            workflow_id=workflow_id,
            blueprint_id=blueprint_id,
            run_name=run_name,
            inputs=inputs or {},
            status="RUNNING",
            triggered_by=triggered_by,
        )
        self.db.add(plan_run)
        self.db.commit()
        self.db.refresh(plan_run)
        return plan_run

    def record_query_snapshot(
        self,
        workflow_id: str,
        query_type: str = "get_progress",
        status: str | None = None,
        current_node_name: str | None = None,
        progress_percent: float | None = None,
        context_snapshot: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> WorkflowQuerySnapshotModel:
        """
        Lưu vết realtime mỗi lần workflow.query được gọi (tiến độ, biến runtime, node hiện tại).
        """
        plan_run = self.get_by_workflow_id(workflow_id)
        snapshot = WorkflowQuerySnapshotModel(
            workflow_id=workflow_id,
            plan_run_id=plan_run.id if plan_run else None,
            query_type=query_type,
            status=status,
            current_node_name=current_node_name,
            progress_percent=progress_percent,
            context_snapshot=context_snapshot,
            payload=payload,
        )
        self.db.add(snapshot)

        # Nếu có cập nhật trạng thái thì cập nhật luôn plan_run cha
        if plan_run and status:
            plan_run.status = status

        self.db.commit()
        self.db.refresh(snapshot)
        return snapshot

    # =========================================================================
    # 2. LƯU KẾT QUẢ KHI WORKFLOW HOÀN TẤT (PlanResultDTO -> Database Models)
    # =========================================================================
    def save_plan_result(
        self,
        plan_result: PlanResultDTO,
        run_name: str | None = None,
        inputs: dict[str, Any] | None = None,
        triggered_by: str | None = None,
    ) -> PlanRunModel:
        """
        Lưu toàn bộ kết quả phiên chạy (PlanResultDTO + list ActionResultDTO + list StepResultDTO)
        vào cơ sở dữ liệu PostgreSQL.
        """
        plan_run = self.get_by_workflow_id(plan_result.workflow_id)

        if not plan_run:
            plan_run = PlanRunModel(
                workflow_id=plan_result.workflow_id,
                blueprint_id=plan_result.blueprint_id,
            )
            self.db.add(plan_run)

        # Cập nhật thông tin tổng quan của Plan
        plan_run.blueprint_id = plan_result.blueprint_id
        plan_run.status = plan_result.status
        plan_run.failed_action_id = plan_result.failed_action_id
        plan_run.error_message = plan_result.error_message
        plan_run.final_context = plan_result.final_context
        plan_run.total_duration_ms = plan_result.total_duration_ms
        plan_run.ended_at = datetime.datetime.now(datetime.timezone.utc)

        if run_name:
            plan_run.run_name = run_name
        if inputs is not None:
            plan_run.inputs = inputs
        if triggered_by:
            plan_run.triggered_by = triggered_by

        if "FALLBACK" in plan_result.status:
            plan_run.is_fallback = True

        # Xóa các kết quả action cũ nếu ghi đè
        plan_run.action_results.clear()

        # Duyệt và map từng ActionResultDTO
        for order_idx, action_dto in enumerate(plan_result.action_results):
            action_model = ActionResultModel(
                action_name=action_dto.action_name,
                action_id=action_dto.action_id,
                execution_order=order_idx,
                status=action_dto.status,
                error_type=action_dto.error_type,
                error_code=action_dto.error_code,
                error_message=action_dto.error_message,
                outputs=action_dto.outputs,
                has_crossed_commit_point=action_dto.has_crossed_commit_point,
                duration_ms=action_dto.duration_ms,
                screenshot_url=action_dto.screenshot_url,
                video_url=action_dto.video_url,
            )

            # Map từng StepResultDTO
            for step_dto in action_dto.step_results:
                step_model = StepResultModel(
                    step_order=step_dto.step_order,
                    step_id=step_dto.step_id,
                    status=step_dto.status,
                    duration_ms=step_dto.duration_ms,
                    assigned_data=step_dto.assigned_data,
                    error_code=step_dto.error_code,
                    error_message=step_dto.error_message,
                )

                # Map từng StepIterationResultDTO nếu có vòng lặp
                if step_dto.iterations:
                    for iter_dto in step_dto.iterations:
                        iter_model = StepIterationResultModel(
                            loop_index=iter_dto.loop_index,
                            loop_item_repr=iter_dto.loop_item_repr,
                            status=iter_dto.status,
                            duration_ms=iter_dto.duration_ms,
                            error_code=iter_dto.error_code,
                            error_message=iter_dto.error_message,
                            extracted_data=iter_dto.extracted_data,
                        )
                        step_model.iterations.append(iter_model)

                action_model.step_results.append(step_model)

            plan_run.action_results.append(action_model)

        self.db.commit()
        self.db.refresh(plan_run)
        return plan_run

    # =========================================================================
    # 3. TRUY VẤN VÀ CHUYỂN ĐỔI NGƯỢC THÀNH DTO
    # =========================================================================
    def get_by_workflow_id(self, workflow_id: str) -> PlanRunModel | None:
        """Tìm bản ghi plan_run theo Temporal workflow_id cùng đầy đủ quan hệ"""
        stmt = (
            select(PlanRunModel)
            .where(PlanRunModel.workflow_id == workflow_id)
            .options(
                selectinload(PlanRunModel.action_results)
                .selectinload(ActionResultModel.step_results)
                .selectinload(StepResultModel.iterations),
                selectinload(PlanRunModel.snapshots),
            )
        )
        return self.db.scalars(stmt).first()

    def get_by_id(self, run_id: str) -> PlanRunModel | None:
        """Tìm bản ghi plan_run theo ID khóa chính"""
        stmt = (
            select(PlanRunModel)
            .where(PlanRunModel.id == run_id)
            .options(
                selectinload(PlanRunModel.action_results)
                .selectinload(ActionResultModel.step_results)
                .selectinload(StepResultModel.iterations),
            )
        )
        return self.db.scalars(stmt).first()

    def list_runs(
        self,
        blueprint_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PlanRunModel]:
        """Danh sách các lượt chạy (hỗ trợ phân trang và lọc)"""
        stmt = select(PlanRunModel).order_by(desc(PlanRunModel.started_at))
        if blueprint_id:
            stmt = stmt.where(PlanRunModel.blueprint_id == blueprint_id)
        if status:
            stmt = stmt.where(PlanRunModel.status == status)

        stmt = stmt.limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    @staticmethod
    def to_plan_result_dto(plan_run: PlanRunModel) -> PlanResultDTO:
        """Chuyển đổi một PlanRunModel từ Database thành PlanResultDTO"""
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
