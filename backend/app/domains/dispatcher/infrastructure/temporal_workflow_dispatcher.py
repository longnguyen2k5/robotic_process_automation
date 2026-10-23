from __future__ import annotations

from datetime import timedelta
import logging
from typing import TYPE_CHECKING

from backend.app.core import config
from backend.app.domains.dispatcher.domain.exceptions import (
    WorkflowDispatchError,
)
from backend.app.domains.dispatcher.domain.interfaces.workflow_dispatcher_interface import (
    IWorkflowDispatcher,
)
from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)
from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import (
    BlueprintRunnerWorkflow,
)
from backend.app.domains.runner.infrastructure.client import get_temporal_client

if TYPE_CHECKING:
    from temporalio.client import Client

logger = logging.getLogger(__name__)


class TemporalWorkflowDispatcher(IWorkflowDispatcher):
    """
    Triển khai IWorkflowDispatcher sử dụng Temporal Python SDK Client.
    Kích hoạt BlueprintRunnerWorkflow bất đồng bộ trên Task Queue được cấu hình.
    """

    def __init__(self, client: Client | None = None) -> None:
        self._client = client

    async def _get_client(self) -> Client:
        if self._client is None:
            self._client = await get_temporal_client()
        return self._client

    async def dispatch(
        self,
        plan_input: PlanRunInput,
        task_queue: str | None = None,
    ) -> str:
        """
        Gửi yêu cầu kích hoạt BlueprintRunnerWorkflow tới Temporal Cluster.
        """
        queue = task_queue or config.DEFAULT_TASK_QUEUE
        try:
            client = await self._get_client()
            logger.info(
                f"📡 Gửi lệnh start_workflow tới Temporal: workflow_id='{plan_input.workflow_id}', "
                f"task_queue='{queue}', blueprint='{plan_input.blueprint_id}'"
            )
            
            handle = await client.start_workflow(
                BlueprintRunnerWorkflow.run,
                plan_input,
                id=plan_input.workflow_id,
                task_queue=queue,
                execution_timeout=timedelta(minutes=30),
            )
            return handle.id
        except Exception as err:
            logger.error(
                f"❌ Lỗi khi khởi chạy Temporal workflow '{plan_input.workflow_id}': {err}"
            )
            raise WorkflowDispatchError(
                f"Không thể kích hoạt workflow '{plan_input.workflow_id}' trên Temporal: {err}"
            ) from err
