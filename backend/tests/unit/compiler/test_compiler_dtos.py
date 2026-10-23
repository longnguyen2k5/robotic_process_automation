from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_action import (
    ParsedActionDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ActionExecutionNode,
    BlueprintAssertionDTO,
    ParsedBlueprintDTO,
    SystemClassification,
    TerminalActionDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_step import (
    LoopControlDTO,
    ParsedInterceptorDTO,
    ParsedStepDTO,
)
from backend.app.domains.compiler.domain.schemas.action import LoopControl
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintClassification,
    BlueprintOptions,
    ErrorStrategy,
    ExecutionOptions,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    GotoStep,
)


class TestCompilerDTOs:
    def test_parsed_step_dto_defaults(self):
        step_dto = ParsedStepDTO(
            step_order=1,
            step_id="s1",
            raw_step_dict={
                "type": "goto",
                "step_id": "s1",
                "target_url": "https://a.com",
            },
        )
        assert step_dto.step_order == 1
        assert step_dto.step_id == "s1"
        assert step_dto.raw_with_vars == {}
        assert step_dto.is_commit is False
        assert step_dto.assign_to is None
        assert step_dto.when is None
        assert step_dto.failed_when is None
        assert step_dto.loop is None
        assert isinstance(step_dto.loop_control, (LoopControl, LoopControlDTO))

    def test_parsed_interceptor_dto(self):
        interceptor_dto = ParsedInterceptorDTO(
            step_id="s_close",
            raw_step_dict={"type": "click", "step_id": "s_close"},
            raw_with_vars={"btn": "close"},
        )
        assert interceptor_dto.step_id == "s_close"
        assert interceptor_dto.raw_step_dict["type"] == "click"
        assert interceptor_dto.raw_with_vars["btn"] == "close"

    def test_executable_step_dto(self):
        goto_step = GotoStep(
            type="goto",
            step_id="step_1",
            scope="web_main",
            target_url="https://pizza.example.com",
        )
        exec_dto = ExecutableStepDTO(step=goto_step)
        assert isinstance(exec_dto, ExecutableStepDTO)
        assert isinstance(exec_dto.step, GotoStep)
        assert exec_dto.step_id == "step_1"
        assert exec_dto.scope == "web_main"
        assert exec_dto.target_url == "https://pizza.example.com"
        assert exec_dto.type == "goto"

    def test_parsed_action_dto(self):
        action_dto = ParsedActionDTO(
            action_id="actions/ACT_TEST",
            options=ExecutionOptions(step_delay_ms=100),
            steps=[],
            assertions=[],
            outputs=["result"],
        )
        assert action_dto.action_id == "actions/ACT_TEST"
        assert action_dto.options.step_delay_ms == 100
        assert action_dto.outputs == ["result"]

    def test_terminal_and_action_execution_node(self):
        action_dto = ParsedActionDTO(
            action_id="actions/ACT_SUBMIT",
            options=ExecutionOptions(),
        )
        comp_action_dto = ParsedActionDTO(
            action_id="actions/ACT_CANCEL",
            options=ExecutionOptions(),
        )

        comp_node = TerminalActionDTO(
            name="rollback_submit",
            stage=1,
            action_id="actions/ACT_CANCEL",
            parsed_action=comp_action_dto,
            data_mapping={"id": "123"},
        )

        node = ActionExecutionNode(
            name="submit_form",
            stage=1,
            action_id="actions/ACT_SUBMIT",
            parsed_action=action_dto,
            data_mapping={"name": "Alex"},
            when=["inputs.ready == True"],
            on_error=ErrorStrategy(business_error="ROLLBACK"),
            rollback_behavior="COMPENSATE",
            compensation_node=comp_node,
        )

        assert node.name == "submit_form"
        assert node.compensation_node.name == "rollback_submit"
        assert node.on_error.business_error == "ROLLBACK"

    def test_parsed_blueprint_dto_structure(self):
        sys_class = SystemClassification(requires_clipboard=False)
        bp_dto = ParsedBlueprintDTO(
            blueprint_id="blueprints/BP_PIZZA",
            description="Pizza checkout process",
            inputs=["user", "items"],
            outputs=["status"],
            classification=BlueprintClassification(department="SALES"),
            system_classification=sys_class,
            options=BlueprintOptions(max_retries=2),
            fallback_blueprint_id="blueprints/BP_FALLBACK",
            init_nodes=[],
            process_nodes=[],
            end_nodes=[],
            assertions=[BlueprintAssertionDTO(that=['status == "OK"'])],
        )

        assert bp_dto.blueprint_id == "blueprints/BP_PIZZA"
        assert bp_dto.fallback_blueprint_id == "blueprints/BP_FALLBACK"
        assert len(bp_dto.assertions) == 1
        assert bp_dto.assertions[0].that == ['status == "OK"']
