from __future__ import annotations

from typing import Protocol

from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)


class IWorkflowDispatcher(Protocol):
    """
    Interface / Protocol định nghĩa phương thức kích hoạt một PlanRun workflow
    trên hệ thống orchestrator bất đồng bộ (Temporal).
    """

    async def dispatch(
        self,
        plan_input: PlanRunInput,
        task_queue: str | None = None,
    ) -> str:
        """
        Kích hoạt workflow trên Orchestrator.
        
        Args:
            plan_input: DTO chứa các thông số cần thiết cho workflow.
            task_queue: Task queue mà worker đang lắng nghe (mặc định lấy từ cấu hình).
            
        Returns:
            workflow_id: ID của workflow đã kích hoạt.
            
        Raises:
            WorkflowDispatchError: Nếu không thể kết nối hoặc khởi chạy workflow.
        """
        ...
