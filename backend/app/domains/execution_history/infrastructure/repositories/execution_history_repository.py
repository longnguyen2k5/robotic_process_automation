from __future__ import annotations

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
)
from backend.app.domains.execution_history.domain.interfaces.execution_history_repository_interface import (
    IExecutionHistoryRepository,
)
from backend.app.infrastructure.database.models import (
    ActionResultModel,
    PlanRunModel,
    StepResultModel,
    WorkflowQuerySnapshotModel,
)
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload


class ExecutionHistoryRepository(IExecutionHistoryRepository):
    """
    Triển khai IExecutionHistoryRepository sử dụng SQLAlchemy Session.
    Cung cấp các thao tác CRUD và truy vấn nâng cao đối với PlanRun và Snapshots.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_plan_run(self, plan_run: PlanRunModel) -> PlanRunModel:
        """Lưu hoặc cập nhật một lượt chạy PlanRun."""
        self.session.add(plan_run)
        self.session.commit()
        self.session.refresh(plan_run)
        return plan_run

    def save_query_snapshot(
        self, snapshot: WorkflowQuerySnapshotModel
    ) -> WorkflowQuerySnapshotModel:
        """Lưu vết một bản ghi snapshot từ workflow query."""
        self.session.add(snapshot)
        self.session.commit()
        self.session.refresh(snapshot)
        return snapshot

    def get_by_workflow_id(self, workflow_id: str) -> PlanRunModel | None:
        """Tìm bản ghi PlanRun theo Temporal workflow_id kèm đầy đủ quan hệ con."""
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
        return self.session.scalars(stmt).first()

    def get_by_id(self, run_id: str) -> PlanRunModel | None:
        """Tìm bản ghi PlanRun theo primary key id kèm quan hệ con."""
        stmt = (
            select(PlanRunModel)
            .where(PlanRunModel.id == run_id)
            .options(
                selectinload(PlanRunModel.action_results)
                .selectinload(ActionResultModel.step_results)
                .selectinload(StepResultModel.iterations),
                selectinload(PlanRunModel.snapshots),
            )
        )
        return self.session.scalars(stmt).first()

    def list_runs(
        self, filter_dto: ExecutionHistoryFilterDTO
    ) -> tuple[list[PlanRunModel], int]:
        """
        Lấy danh sách các lượt chạy dựa theo bộ lọc phân trang.
        Returns: (danh_sách_runs, tổng_số_bản_ghi)
        """
        base_query = select(PlanRunModel)

        if filter_dto.blueprint_id:
            base_query = base_query.where(
                PlanRunModel.blueprint_id.ilike(f"%{filter_dto.blueprint_id}%")
            )
        if filter_dto.status:
            status_upper = filter_dto.status.upper()
            if status_upper == "SUCCESS":
                base_query = base_query.where(
                    PlanRunModel.status.in_(["SUCCESS", "SUCCESS_VIA_FALLBACK", "COMPLETED"])
                )
            elif status_upper == "RUNNING":
                base_query = base_query.where(
                    PlanRunModel.status.in_(["RUNNING", "PENDING"])
                )
            elif status_upper == "FAILED":
                base_query = base_query.where(
                    PlanRunModel.status.in_(["FAILED", "CANCELLED", "TERMINATED", "TIMED_OUT", "ROLLBACK_FAILED"])
                )
            else:
                base_query = base_query.where(PlanRunModel.status == filter_dto.status)

        if filter_dto.workflow_id:
            search_pattern = f"%{filter_dto.workflow_id}%"
            base_query = base_query.where(
                or_(
                    PlanRunModel.workflow_id.ilike(search_pattern),
                    PlanRunModel.run_name.ilike(search_pattern),
                    PlanRunModel.blueprint_id.ilike(search_pattern),
                )
            )
        if filter_dto.run_name and not filter_dto.workflow_id:
            base_query = base_query.where(
                PlanRunModel.run_name.ilike(f"%{filter_dto.run_name}%")
            )
        if filter_dto.change_id:
            base_query = base_query.where(
                PlanRunModel.change_id == filter_dto.change_id
            )
        if filter_dto.batch_id:
            base_query = base_query.where(
                PlanRunModel.batch_id == filter_dto.batch_id
            )
        if filter_dto.date_from:
            base_query = base_query.where(
                PlanRunModel.started_at >= filter_dto.date_from
            )
        if filter_dto.date_to:
            base_query = base_query.where(PlanRunModel.started_at <= filter_dto.date_to)


        # Đếm tổng số lượng bản ghi thỏa điều kiện
        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = self.session.scalar(count_stmt) or 0

        # Lấy dữ liệu phân trang
        paged_stmt = (
            base_query.order_by(desc(PlanRunModel.started_at))
            .limit(filter_dto.limit)
            .offset(filter_dto.offset)
            .options(
                selectinload(PlanRunModel.action_results),
            )
        )
        records = list(self.session.scalars(paged_stmt).all())
        return records, total_count

    def list_snapshots_by_workflow_id(
        self, workflow_id: str
    ) -> list[WorkflowQuerySnapshotModel]:
        """Lấy danh sách các snapshot tiến độ theo workflow_id sắp xếp theo thời gian."""
        stmt = (
            select(WorkflowQuerySnapshotModel)
            .where(WorkflowQuerySnapshotModel.workflow_id == workflow_id)
            .order_by(desc(WorkflowQuerySnapshotModel.queried_at))
        )
        return list(self.session.scalars(stmt).all())

    def list_runs_by_batch_id(self, batch_id: str) -> list[PlanRunModel]:
        """Lấy danh sách tất cả các lượt chạy thuộc một nhóm batch."""
        stmt = (
            select(PlanRunModel)
            .where(PlanRunModel.batch_id == batch_id)
            .order_by(PlanRunModel.started_at)
            .options(
                selectinload(PlanRunModel.action_results),
            )
        )
        return list(self.session.scalars(stmt).all())

