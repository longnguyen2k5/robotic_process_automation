import pytest
from backend.app.domains.compiler.application.compiler_service import (
    RPACompiler,
)
from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_step import (
    ParsedStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    AppClickStep,
    AppLaunchStep,
    ClickStep,
    FillStep,
    GotoStep,
)
from pydantic import ValidationError


class TestRPACompiler:
    @pytest.fixture
    def compiler(self):
        return RPACompiler()

    def test_compile_goto_step(self, compiler):
        raw_step = {
            "type": "goto",
            "step_id": "step_open_pizza_express",
            "scope": "web_main",
            "target_url": "{{ target_url }}",
        }
        parsed_step = ParsedStepDTO(
            step_order=1,
            step_id="step_open_pizza_express",
            raw_step_dict=raw_step,
            raw_with_vars={"target_url": "{{ app_base_url }}/sample_page.html"},
        )

        context = {"app_base_url": "http://localhost:8000"}
        executable = compiler.compile_step(parsed_step, context)

        assert isinstance(executable, ExecutableStepDTO)
        assert isinstance(executable.step, GotoStep)
        assert executable.step_id == "step_open_pizza_express"
        assert executable.scope == "web_main"
        assert executable.target_url == "http://localhost:8000/sample_page.html"

    def test_compile_fill_step_sample_page_customer_name(self, compiler):
        # Mô phỏng điền customer name trên sample_page.html
        raw_step = {
            "type": "fill",
            "step_id": "step_fill_customer",
            "scope": "web_main",
            "target": "domains/pizza/inventory/targets/TXT_CUSTOMER_NAME",
            "input_value": "{{ customer_name }}",
            "typing_delay_ms": "{{ delay }}",
        }
        target_dict = {
            "dom": {
                "ancestry_chain": [
                    {
                        "physical": {
                            "tag_name": "div",
                            "stable_attributes": {"class": "main-order-root"},
                        }
                    }
                ],
                "target": {
                    "physical": {
                        "tag_name": "input",
                        "stable_attributes": {
                            "type": "text",
                            "placeholder": "Enter full name",
                        },
                    }
                },
            }
        }
        parsed_step = ParsedStepDTO(
            step_order=2,
            step_id="step_fill_customer",
            raw_step_dict=raw_step,
            raw_target_dict=target_dict,
            raw_with_vars={
                "customer_name": "{{ inputs.customer_name }}",
                "delay": "{{ inputs.typing_delay }}",
            },
        )

        context = {
            "inputs": {
                "customer_name": "John Doe",
                "typing_delay": 50,
            }
        }

        executable = compiler.compile_step(parsed_step, context)

        assert isinstance(executable, ExecutableStepDTO)
        assert isinstance(executable.step, FillStep)
        assert executable.scope == "web_main"
        assert executable.input_value == "John Doe"
        assert executable.typing_delay_ms == 50
        assert (
            executable.target.dom.target.physical.stable_attributes["placeholder"]
            == "Enter full name"
        )

    def test_compile_click_step_sample_page_pizza_size(self, compiler):
        # Mô phỏng click chọn size Large
        raw_step = {
            "type": "click",
            "step_id": "step_click_size",
            "scope": "web_main",
            "target": "domains/pizza/inventory/targets/BTN_PIZZA_SIZE",
            "force_interaction": True,
            "timeout_ms": 10000,
        }
        target_dict = {
            "dom": {
                "ancestry_chain": [
                    {
                        "physical": {
                            "tag_name": "div",
                            "stable_attributes": {"id": "pizza-size-container"},
                        }
                    }
                ],
                "target": {
                    "physical": {
                        "tag_name": "div",
                        "stable_attributes": {
                            "data-group": "pizza-size",
                            "data-val": "{{ size }}",
                        },
                    },
                    "text": {"exact_match": "{{ size }}"},
                },
            }
        }

        parsed_step = ParsedStepDTO(
            step_order=3,
            step_id="step_click_size",
            raw_step_dict=raw_step,
            raw_target_dict=target_dict,
            raw_with_vars={"size": "{{ inputs.selected_size }}"},
        )

        context = {"inputs": {"selected_size": "Large"}}
        executable = compiler.compile_step(parsed_step, context)

        assert isinstance(executable, ExecutableStepDTO)
        assert isinstance(executable.step, ClickStep)
        assert executable.scope == "web_main"
        assert executable.target.dom.target.text.exact_match == "Large"
        assert (
            executable.target.dom.target.physical.stable_attributes["data-val"]
            == "Large"
        )
        assert executable.force_interaction is True
        assert executable.timeout_ms == 10000

    def test_compile_step_undefined_variable_raises_error(self, compiler):
        raw_step = {
            "type": "goto",
            "step_id": "step_goto_missing",
            "scope": "web_main",
            "target_url": "{{ target_url }}",
        }
        parsed_step = ParsedStepDTO(
            step_order=1,
            step_id="step_goto_missing",
            raw_step_dict=raw_step,
            raw_with_vars={"target_url": "{{ non_existent_variable }}"},
        )

        with pytest.raises(ValueError) as exc:
            compiler.compile_step(parsed_step, context={})
        assert "❌ LỖI NỘI SUY BIẾN" in str(exc.value)

    def test_compile_step_invalid_schema_after_rendering_raises_error(self, compiler):
        # Step thiếu target_url bắt buộc của GotoStep
        raw_step = {
            "type": "goto",
            "step_id": "step_broken_goto",
            "scope": "web_main",
        }
        parsed_step = ParsedStepDTO(
            step_order=1,
            step_id="step_broken_goto",
            raw_step_dict=raw_step,
            raw_with_vars={},
        )

        with pytest.raises(ValidationError):
            compiler.compile_step(parsed_step, context={})

    def test_compile_app_click_step_with_dynamic_target(self, compiler):
        raw_step = {
            "type": "app_click",
            "step_id": "step_click_row",
            "scope": "sap",
            "target": "inventory/targets/GRID_ROW",
        }
        raw_target = {
            "target_id": "inventory/targets/GRID_ROW",
            "name": "Row {{ item.row_idx }}",
            "protocol": {
                "engine": "uia",
                "path": [
                    {"name": "Data Grid", "control_type": "Window"},
                    {"automation_id": "row_{{ item.row_idx }}", "control_type": "Button"},
                ],
            },
        }
        parsed_step = ParsedStepDTO(
            step_order=1,
            step_id="step_click_row",
            raw_step_dict=raw_step,
            raw_target_dict=raw_target,
        )

        context = {"item": {"row_idx": 42}}
        executable = compiler.compile_step(parsed_step, context)

        assert isinstance(executable, ExecutableStepDTO)
        assert isinstance(executable.step, AppClickStep)
        assert executable.type == "app_click"
        assert executable.scope == "sap"
        assert executable.resolved_target is not None
        assert executable.resolved_target.name == "Row 42"
        assert executable.resolved_target.protocol.path[1].automation_id == "row_42"

    def test_compile_app_launch_step_with_dynamic_launch_config(self, compiler):
        raw_step = {
            "type": "app_launch",
            "step_id": "step_launch_sap",
            "launch_config": "inventory/launch_configs/SAP",
            "assign_scope": "sap",
        }
        raw_launch = {
            "config_id": "inventory/launch_configs/SAP",
            "command": ["saplogon.exe"],
            "args": ["/client={{ inputs.client }}", "/user={{ inputs.username }}"],
            "workingDir": "C:/Program Files/SAP/{{ inputs.env }}",
        }
        parsed_step = ParsedStepDTO(
            step_order=1,
            step_id="step_launch_sap",
            raw_step_dict=raw_step,
            raw_launch_config_dict=raw_launch,
        )

        context = {
            "inputs": {
                "client": "100",
                "username": "ADMIN",
                "env": "PROD",
            }
        }
        executable = compiler.compile_step(parsed_step, context)

        assert isinstance(executable, ExecutableStepDTO)
        assert isinstance(executable.step, AppLaunchStep)
        assert executable.type == "app_launch"
        assert executable.assign_scope == "sap"
        assert executable.resolved_launch_config is not None
        assert executable.resolved_launch_config.command == ["saplogon.exe"]
        assert executable.resolved_launch_config.args == ["/client=100", "/user=ADMIN"]
        assert executable.resolved_launch_config.working_dir == "C:/Program Files/SAP/PROD"


