from unittest.mock import AsyncMock, MagicMock
import pytest

from backend.app.domains.dispatcher.domain.exceptions import (
    WorkflowDispatchError,
)
from backend.app.domains.dispatcher.infrastructure.temporal_workflow_dispatcher import (
    TemporalWorkflowDispatcher,
)
from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)
from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import (
    BlueprintRunnerWorkflow,
)


@pytest.mark.asyncio
async def test_temporal_workflow_dispatcher_success():
    mock_client = AsyncMock()
    mock_handle = MagicMock()
    mock_handle.id = "wf_12345"
    mock_client.start_workflow.return_value = mock_handle

    dispatcher = TemporalWorkflowDispatcher(client=mock_client)
    plan_input = PlanRunInput(
        blueprint_id="blueprints/pizza.yaml",
        workflow_id="wf_12345",
        inputs={"size": "M"},
    )

    wf_id = await dispatcher.dispatch(plan_input, task_queue="rpa-custom-queue")

    from datetime import timedelta

    assert wf_id == "wf_12345"
    mock_client.start_workflow.assert_called_once_with(
        BlueprintRunnerWorkflow.run,
        plan_input,
        id="wf_12345",
        task_queue="rpa-custom-queue",
        execution_timeout=timedelta(minutes=30),
    )


@pytest.mark.asyncio
async def test_temporal_workflow_dispatcher_failure():
    mock_client = AsyncMock()
    mock_client.start_workflow.side_effect = ConnectionError("Cannot reach Temporal host")

    dispatcher = TemporalWorkflowDispatcher(client=mock_client)
    plan_input = PlanRunInput(
        blueprint_id="blueprints/pizza.yaml",
        workflow_id="wf_12345",
    )

    with pytest.raises(WorkflowDispatchError) as exc_info:
        await dispatcher.dispatch(plan_input)

    assert "Cannot reach Temporal host" in str(exc_info.value)
