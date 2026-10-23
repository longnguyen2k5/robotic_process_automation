from __future__ import annotations

import logging
from typing import Any

from backend.app.domains.execution_history.application.dtos.workflow_query_dtos import (
    WorkflowProgressDTO,
    WorkflowRuntimeStateDTO,
)
from backend.app.domains.runner.application.dtos.plan_result_dto import (
    PlanResultDTO,
)
from backend.app.domains.runner.infrastructure.client import get_temporal_client
from temporalio.client import (
    Client,
    WorkflowExecutionDescription,
    WorkflowExecutionStatus,
    WorkflowHandle,
)

logger = logging.getLogger(__name__)


class TemporalExecutionFetcherService:
    """
    Service chuyên trách giao tiếp trực tiếp với Temporal Client để:
    - Lấy thông tin trạng thái Workflow qua describe()
    - Truy vấn tiến độ qua các @workflow.query (get_progress, get_runtime_state, get_context)
    - Nhận kết quả cuối cùng qua result()
    """

    def __init__(self, client: Client | None = None) -> None:
        self._client = client

    async def _get_client(self) -> Client:
        if self._client is None:
            self._client = await get_temporal_client()
        return self._client

    async def get_workflow_handle(self, workflow_id: str) -> WorkflowHandle:
        """Lấy WorkflowHandle từ Temporal Client."""
        client = await self._get_client()
        return client.get_workflow_handle(workflow_id)

    async def fetch_workflow_description(
        self, workflow_id: str
    ) -> WorkflowExecutionDescription:
        """
        Lấy mô tả chi tiết của workflow (status, start_time, close_time, execution_time...).
        """
        handle = await self.get_workflow_handle(workflow_id)
        return await handle.describe()

    async def is_workflow_running(self, workflow_id: str) -> bool:
        """Kiểm tra xem workflow có đang chạy hay không."""
        desc = await self.fetch_workflow_description(workflow_id)
        return desc.status == WorkflowExecutionStatus.RUNNING

    async def query_progress(self, workflow_id: str) -> WorkflowProgressDTO | dict[str, Any]:
        """
        Gửi query 'get_progress' tới Temporal Workflow để lấy tiến độ thời gian thực.
        """
        try:
            handle = await self.get_workflow_handle(workflow_id)
            result = await handle.query("get_progress")
            if isinstance(result, (WorkflowProgressDTO, dict)):
                return result
            raise ValueError(f"Dữ liệu query progress không đúng định dạng: {type(result)}")
        except Exception as e:
            logger.error(f"❌ Lỗi khi query progress từ workflow '{workflow_id}': {e}")
            raise

    async def query_runtime_state(self, workflow_id: str) -> WorkflowRuntimeStateDTO | dict[str, Any]:
        """
        Gửi query 'get_runtime_state' tới Temporal Workflow để lấy snapshot đầy đủ.
        """
        try:
            handle = await self.get_workflow_handle(workflow_id)
            result = await handle.query("get_runtime_state")
            if isinstance(result, (WorkflowRuntimeStateDTO, dict)):
                return result
            raise ValueError(
                f"Dữ liệu query runtime state không đúng định dạng: {type(result)}"
            )
        except Exception as e:
            logger.error(f"❌ Lỗi khi query runtime state từ workflow '{workflow_id}': {e}")
            raise

    async def query_context(self, workflow_id: str) -> dict[str, Any]:
        """Gửi query 'get_context' lấy các biến runtime context."""
        try:
            handle = await self.get_workflow_handle(workflow_id)
            result = await handle.query("get_context")
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.error(f"❌ Lỗi khi query context từ workflow '{workflow_id}': {e}")
            raise

    async def fetch_final_result(self, workflow_id: str) -> PlanResultDTO | dict[str, Any]:
        """
        Lấy kết quả PlanResultDTO của workflow khi đã kết thúc (thành công hoặc thất bại có kiểm soát).
        """
        try:
            handle = await self.get_workflow_handle(workflow_id)
            result = await handle.result()
            if isinstance(result, (PlanResultDTO, dict)):
                return result
            raise ValueError(f"Kết quả workflow không phải PlanResultDTO: {type(result)}")
        except Exception as e:
            logger.error(f"❌ Lỗi khi fetch kết quả cuối từ workflow '{workflow_id}': {e}")
            raise
