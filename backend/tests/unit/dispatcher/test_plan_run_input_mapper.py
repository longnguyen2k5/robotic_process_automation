import pytest
from backend.app.api.v1.plans.requests import PlanCreateRequest
from backend.app.domains.compiler.domain.schemas.blueprint import BlueprintOptions
from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
)
from backend.app.domains.dispatcher.application.mappers.plan_run_input_mapper import (
    PlanRunInputMapper,
)
from backend.app.domains.runner.application.dtos.plan_run_input import (
    PlanRunInput,
)


def test_mapper_from_request_to_command():
    request = PlanCreateRequest(
        blueprint_id="blueprints/pizza.yaml",
        run_name="Test Run 1",
        inputs={"customer": "Nguyen Van A", "size": "L"},
        options_override=BlueprintOptions(max_retries=5),
    )

    command = PlanRunInputMapper.from_request(
        request=request,
        triggered_by="operator_user",
        task_queue="custom-queue",
    )

    assert command.blueprint_id == "blueprints/pizza.yaml"
    assert command.run_name == "Test Run 1"
    assert command.inputs == {"customer": "Nguyen Van A", "size": "L"}
    assert command.options_override is not None
    assert command.options_override.max_retries == 5
    assert command.triggered_by == "operator_user"
    assert command.task_queue == "custom-queue"


def test_mapper_to_plan_run_input():
    command = DispatchPlanCommand(
        blueprint_id="blueprints/shopping_cart.yaml",
        run_name="Cart Run",
        inputs={"item_id": 123, "qty": 2},
        options_override=BlueprintOptions(global_timeout_ms=15000),
    )

    wf_id = "wf_bp_shopping_cart_12345_abcd1234"
    plan_input = PlanRunInputMapper.to_plan_run_input(command=command, workflow_id=wf_id)

    assert isinstance(plan_input, PlanRunInput)
    assert plan_input.blueprint_id == "blueprints/shopping_cart.yaml"
    assert plan_input.workflow_id == wf_id
    assert plan_input.run_name == "Cart Run"
    assert plan_input.inputs["item_id"] == 123
    assert plan_input.inputs["qty"] == 2
    assert "_options_override" in plan_input.inputs
    assert plan_input.inputs["_options_override"]["global_timeout_ms"] == 15000
