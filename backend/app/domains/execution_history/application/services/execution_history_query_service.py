from __future__ import annotations

from typing import Any

from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
)
from backend.app.domains.execution_history.domain.interfaces.execution_history_repository_interface import (
    IExecutionHistoryRepository,
)
from backend.app.infrastructure.database.models import (
    PlanRunModel,
    WorkflowQuerySnapshotModel,
)


class ExecutionHistoryQueryService:
    """
    Service chuyên trách truy vấn dữ liệu lịch sử thực thi và snapshots từ Database
    để phục vụ giao diện Frontend Portal và REST API.
    """

    def __init__(self, repository: IExecutionHistoryRepository) -> None:
        self.repository = repository

    def get_run_detail(self, run_id: str) -> PlanRunModel | None:
        """Lấy chi tiết toàn bộ cây thực thi (PlanRun -> ActionResults -> StepResults)."""
        return self.repository.get_by_id(run_id)

    def get_run_by_workflow_id(self, workflow_id: str) -> PlanRunModel | None:
        """Lấy chi tiết lượt chạy theo Temporal workflow_id."""
        return self.repository.get_by_workflow_id(workflow_id)

    def get_run_smart(self, identifier: str) -> PlanRunModel | None:
        """
        Tra cứu lượt chạy thông minh:
        Thử theo ID (Database UUID) trước, nếu không có thì thử theo Temporal workflow_id.
        """
        run = self.repository.get_by_id(identifier)
        if not run:
            run = self.repository.get_by_workflow_id(identifier)
        return run


    def list_runs(
        self, filter_dto: ExecutionHistoryFilterDTO
    ) -> dict[str, Any]:
        """
        Lấy danh sách các lượt chạy có hỗ trợ phân trang và bộ lọc.
        """
        runs, total_count = self.repository.list_runs(filter_dto)

        # Tính toán phân trang
        limit = filter_dto.limit or 50
        offset = filter_dto.offset or 0
        current_page = (offset // limit) + 1
        total_pages = (total_count + limit - 1) // limit if total_count > 0 else 1

        return {
            "total": total_count,
            "page": current_page,
            "page_size": limit,
            "total_pages": total_pages,
            "items": runs,
        }

    def get_workflow_snapshots(
        self, workflow_id: str
    ) -> list[WorkflowQuerySnapshotModel]:
        """Lấy toàn bộ lịch sử snapshot tiến độ của một workflow."""
        return self.repository.list_snapshots_by_workflow_id(workflow_id)

    def get_runs_by_batch_id(self, batch_id: str) -> list[PlanRunModel]:
        """Lấy danh sách tất cả các lượt chạy trong một nhóm batch."""
        return self.repository.list_runs_by_batch_id(batch_id)

