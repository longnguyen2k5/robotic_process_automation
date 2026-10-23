from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
    DispatchResultDTO,
)
from backend.app.domains.dispatcher.application.mappers.plan_run_input_mapper import (
    PlanRunInputMapper,
)
from backend.app.domains.dispatcher.domain.exceptions import (
    InvalidPlanInputError,
)
from backend.app.domains.dispatcher.domain.interfaces.workflow_dispatcher_interface import (
    IWorkflowDispatcher,
)
from backend.app.domains.dispatcher.domain.interfaces.workflow_id_generator_interface import (
    IWorkflowIdGenerator,
)
from backend.app.domains.dispatcher.domain.services.workflow_id_generator import (
    DefaultWorkflowIdGenerator,
)

if TYPE_CHECKING:
    from backend.app.domains.execution_history.application.services.execution_history_sync_service import (
        ExecutionHistorySyncService,
    )

logger = logging.getLogger(__name__)


class PlanDispatcherService:
    """
    Application Service điều phối toàn bộ quy trình kích hoạt (dispatch) PlanRun:
    1. Sinh định danh Workflow ID độc nhất.
    2. Chuyển đổi tham số sang PlanRunInput DTO.
    3. Kích hoạt BlueprintRunnerWorkflow trên Temporal.
    4. Ghi nhận trạng thái RUNNING ban đầu vào PostgreSQL Database qua ExecutionHistorySyncService.
    5. Trả về kết quả DispatchResultDTO.

    Đảm bảo tuyệt đối không có God Function, mỗi phương thức ngắn gọn và thuần túy điều phối.
    """

    def __init__(
        self,
        dispatcher: IWorkflowDispatcher,
        id_generator: IWorkflowIdGenerator | None = None,
        mapper: PlanRunInputMapper | None = None,
        history_sync_service: ExecutionHistorySyncService | None = None,
    ) -> None:
        self.dispatcher = dispatcher
        self.id_generator = id_generator or DefaultWorkflowIdGenerator()
        self.mapper = mapper or PlanRunInputMapper()
        self.history_sync_service = history_sync_service

    async def dispatch_plan(
        self,
        command: DispatchPlanCommand,
    ) -> DispatchResultDTO:
        """
        Kích hoạt một PlanRun trên Temporal và lưu trạng thái khởi chạy ban đầu.
        """
        if not command.blueprint_id or not command.blueprint_id.strip():
            raise InvalidPlanInputError("blueprint_id không được để trống khi dispatch Plan.")

        # 1. Sinh định danh Workflow ID
        workflow_id = self.id_generator.generate(blueprint_id=command.blueprint_id)

        # 2. Map sang PlanRunInput DTO
        plan_input = self.mapper.to_plan_run_input(
            command=command,
            workflow_id=workflow_id,
        )

        # 3. Kích hoạt Workflow bất đồng bộ trên Temporal
        dispatched_wf_id = await self.dispatcher.dispatch(
            plan_input=plan_input,
            task_queue=command.task_queue,
        )

        # 4. Ghi nhận trạng thái ban đầu vào DB nếu có history_sync_service
        if self.history_sync_service is not None:
            try:
                await self.history_sync_service.record_initial_dispatch(
                    workflow_id=dispatched_wf_id,
                    blueprint_id=command.blueprint_id,
                    run_name=command.run_name,
                    inputs=command.inputs,
                    triggered_by=command.triggered_by,
                    change_id=command.change_id,
                    schedule_id=command.schedule_id,
                    batch_id=command.batch_id,
                )
            except Exception as e:
                logger.warning(
                    f"⚠️ Không thể lưu trạng thái ban đầu vào DB cho workflow '{dispatched_wf_id}': {e}"
                )

        logger.info(
            f"🚀 Đã dispatch thành công Plan '{command.blueprint_id}' -> Workflow ID: {dispatched_wf_id}"
        )

        return DispatchResultDTO(
            workflow_id=dispatched_wf_id,
            blueprint_id=command.blueprint_id,
            run_name=command.run_name,
            status="RUNNING",
        )
