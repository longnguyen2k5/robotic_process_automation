from __future__ import annotations

from typing import Protocol

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
)
from backend.app.infrastructure.database.models import (
    PlanRunModel,
    WorkflowQuerySnapshotModel,
)


class IExecutionHistoryRepository(Protocol):
    """
    Interface / Protocol định nghĩa các thao tác lưu trữ và truy vấn
    lịch sử thực thi workflow vào cơ sở dữ liệu.
    """

    def save_plan_run(self, plan_run: PlanRunModel) -> PlanRunModel:
        """Lưu hoặc cập nhật một lượt chạy PlanRun kèm danh sách ActionResults/StepResults"""
        ...

    def save_query_snapshot(
        self, snapshot: WorkflowQuerySnapshotModel
    ) -> WorkflowQuerySnapshotModel:
        """Lưu vết một snapshot từ workflow.query"""
        ...

    def get_by_workflow_id(self, workflow_id: str) -> PlanRunModel | None:
        """Tìm bản ghi PlanRun theo Temporal workflow_id kèm đầy đủ quan hệ con"""
        ...

    def get_by_id(self, run_id: str) -> PlanRunModel | None:
        """Tìm bản ghi PlanRun theo primary key id"""
        ...

    def list_runs(
        self, filter_dto: ExecutionHistoryFilterDTO
    ) -> tuple[list[PlanRunModel], int]:
        """
        Lấy danh sách các lượt chạy dựa theo bộ lọc phân trang.
        Returns: (danh_sách_runs, tổng_số_bản_ghi)
        """
        ...

    def list_snapshots_by_workflow_id(
        self, workflow_id: str
    ) -> list[WorkflowQuerySnapshotModel]:
        """Lấy danh sách các snapshot tiến độ theo workflow_id sắp xếp theo thời gian"""
        ...

    def list_runs_by_batch_id(self, batch_id: str) -> list[PlanRunModel]:
        """Lấy danh sách các lượt chạy thuộc một nhóm batch"""
        ...

