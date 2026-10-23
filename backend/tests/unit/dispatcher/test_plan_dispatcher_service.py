from unittest.mock import AsyncMock, MagicMock
import pytest

from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
    DispatchResultDTO,
)
from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
    PlanDispatcherService,
)
from backend.app.domains.dispatcher.domain.exceptions import (
    InvalidPlanInputError,
    WorkflowDispatchError,
)
from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)


@pytest.mark.asyncio
async def test_dispatch_plan_success():
    mock_dispatcher = AsyncMock()
    mock_dispatcher.dispatch.return_value = "wf_bp_test_123_456"

    mock_id_gen = MagicMock()
    mock_id_gen.generate.return_value = "wf_bp_test_123_456"

    mock_sync_service = AsyncMock()

    service = PlanDispatcherService(
        dispatcher=mock_dispatcher,
        id_generator=mock_id_gen,
        history_sync_service=mock_sync_service,
    )

    command = DispatchPlanCommand(
        blueprint_id="blueprints/pizza.yaml",
        run_name="Pizza Order",
        inputs={"address": "Hanoi"},
        triggered_by="tester",
    )

    result = await service.dispatch_plan(command)

    assert isinstance(result, DispatchResultDTO)
    assert result.workflow_id == "wf_bp_test_123_456"
    assert result.blueprint_id == "blueprints/pizza.yaml"
    assert result.run_name == "Pizza Order"
    assert result.status == "RUNNING"

    # Verify calls
    mock_id_gen.generate.assert_called_once_with(blueprint_id="blueprints/pizza.yaml")
    mock_dispatcher.dispatch.assert_called_once()
    assert isinstance(mock_dispatcher.dispatch.call_args[1]["plan_input"], PlanRunInput)
    mock_sync_service.record_initial_dispatch.assert_called_once_with(
        workflow_id="wf_bp_test_123_456",
        blueprint_id="blueprints/pizza.yaml",
        run_name="Pizza Order",
        inputs={"address": "Hanoi"},
        triggered_by="tester",
        change_id=None,
        schedule_id=None,
        batch_id=None,
    )


@pytest.mark.asyncio
async def test_dispatch_plan_empty_blueprint_error():
    mock_dispatcher = AsyncMock()
    service = PlanDispatcherService(dispatcher=mock_dispatcher)

    command = DispatchPlanCommand(blueprint_id="")

    with pytest.raises(InvalidPlanInputError):
        await service.dispatch_plan(command)


@pytest.mark.asyncio
async def test_dispatch_plan_workflow_dispatch_error():
    mock_dispatcher = AsyncMock()
    mock_dispatcher.dispatch.side_effect = WorkflowDispatchError("Temporal Server down")

    service = PlanDispatcherService(dispatcher=mock_dispatcher)
    command = DispatchPlanCommand(blueprint_id="blueprints/pizza.yaml")

    with pytest.raises(WorkflowDispatchError):
        await service.dispatch_plan(command)
