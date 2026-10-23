from __future__ import annotations

from typing import Protocol


class IWorkflowIdGenerator(Protocol):
    """
    Interface / Protocol định nghĩa chiến lược sinh Workflow ID duy nhất
    và thân thiện với việc trace/audit log.
    """

    def generate(
        self,
        blueprint_id: str,
        custom_prefix: str | None = None,
    ) -> str:
        """
        Sinh một Workflow ID duy nhất.
        
        Args:
            blueprint_id: Mã blueprint cần chạy.
            custom_prefix: Tiền tố tùy chỉnh nếu có.
            
        Returns:
            workflow_id: Chuỗi ID duy nhất cho workflow.
        """
        ...
