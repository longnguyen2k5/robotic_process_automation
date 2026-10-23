from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
)
from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)

if TYPE_CHECKING:
    from backend.app.api.v1.plans.requests import PlanCreateRequest


class PlanRunInputMapper:
    """
    Mapper chịu trách nhiệm thuần túy chuyển đổi giữa:
    - API PlanCreateRequest
    - Application DispatchPlanCommand
    - Runner PlanRunInput DTO (Temporal Data Transfer Object)
    """

    @staticmethod
    def to_plan_run_input(
        command: DispatchPlanCommand,
        workflow_id: str,
    ) -> PlanRunInput:
        """
        Chuyển đổi từ DispatchPlanCommand thành PlanRunInput (DTO thuần dataclass cho Temporal).
        """
        inputs_payload = dict(command.inputs) if command.inputs else {}

        # Nếu có options_override thì đưa vào namespace options nếu cần
        if command.options_override is not None:
            if hasattr(command.options_override, "model_dump"):
                inputs_payload["_options_override"] = command.options_override.model_dump()
            elif isinstance(command.options_override, dict):
                inputs_payload["_options_override"] = command.options_override

        return PlanRunInput(
            blueprint_id=command.blueprint_id,
            workflow_id=workflow_id,
            inputs=inputs_payload,
            run_name=command.run_name,
            change_id=command.change_id,
            schedule_id=command.schedule_id,
            batch_id=command.batch_id,
            triggered_by=command.triggered_by,
        )

    @staticmethod
    def from_request(
        request: PlanCreateRequest,
        triggered_by: str | None = None,
        task_queue: str | None = None,
    ) -> DispatchPlanCommand:
        """
        Chuyển đổi từ FastAPI PlanCreateRequest thành DispatchPlanCommand.
        """
        return DispatchPlanCommand(
            blueprint_id=request.blueprint_id,
            run_name=request.run_name,
            inputs=request.inputs or {},
            options_override=request.options_override,
            triggered_by=triggered_by,
            task_queue=task_queue,
        )
