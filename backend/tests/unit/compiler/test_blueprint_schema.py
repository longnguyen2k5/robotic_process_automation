import pytest
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintActions,
    BlueprintActionStep,
    BlueprintClassification,
    BlueprintOptions,
    BlueprintSchema,
    CompensateConfig,
    ErrorStrategy,
    ExecutionOptions,
)
from pydantic import ValidationError


class TestBlueprintSchema:
    def test_execution_options_defaults_and_forbid_extra(self):
        opts = ExecutionOptions()
        assert opts.screenshot_level == "on_fail"
        assert opts.record_video == "retain-on-failure"
        assert opts.step_delay_ms == 0
        assert opts.dry_run is False

        with pytest.raises(ValidationError):
            ExecutionOptions(invalid_key=True)

        # BlueprintOptions should also forbid browser_config now
        with pytest.raises(ValidationError):
            BlueprintOptions(browser_config={"headless": True})

    def test_blueprint_options_constraints(self):
        opts = BlueprintOptions(max_retries=3, global_timeout_ms=60000)
        assert opts.max_retries == 3
        assert opts.global_timeout_ms == 60000

        # max_retries > 5 raises error
        with pytest.raises(ValidationError):
            BlueprintOptions(max_retries=6)

        # max_retries < 0 raises error
        with pytest.raises(ValidationError):
            BlueprintOptions(max_retries=-1)

    def test_blueprint_classification(self):
        c = BlueprintClassification(
            department="SALES",
            sensitivity_level="HIGH",
            compliance_tags=["GDPR", "PCI-DSS"],
        )
        assert c.department == "SALES"
        assert c.sensitivity_level == "HIGH"
        assert len(c.compliance_tags) == 2

    def test_error_strategy_and_compensate_config(self):
        err = ErrorStrategy(business_error="ROLLBACK", system_error="FALLBACK")
        assert err.business_error == "ROLLBACK"
        assert err.system_error == "FALLBACK"

        comp = CompensateConfig(
            name="rollback_pizza_order",
            action_id="actions/ACT_CANCEL_ORDER",
            data_mapping={"order_id": "{{ outputs.create_order.id }}"},
        )
        assert comp.name == "rollback_pizza_order"
        assert comp.action_id == "actions/ACT_CANCEL_ORDER"

    def test_blueprint_action_step(self):
        step = BlueprintActionStep(
            name="fill_order_form",
            action_id="actions/ACT_FILL_ORDER",
            stage=1,
            data_mapping={"customer_name": "{{ inputs.customer_name }}"},
            when=['inputs.customer_name != ""'],
            on_error=ErrorStrategy(business_error="ROLLBACK"),
            compensate=CompensateConfig(
                name="clear_form",
                action_id="actions/ACT_CLEAR_FORM",
            ),
        )
        assert step.name == "fill_order_form"
        assert step.on_error.business_error == "ROLLBACK"
        assert step.compensate is not None

    def test_blueprint_actions_requires_process(self):
        # process không được rỗng
        with pytest.raises(ValidationError):
            BlueprintActions(process=[])

    def test_blueprint_schema_valid_full(self):
        bp_data = {
            "blueprint_id": "blueprints/BP_PIZZA_ORDER",
            "description": "Blueprint automating Luigi's Pizza Studio checkout",
            "inputs": ["customer_name", "phone", "email", "pizza_size", "toppings"],
            "outputs": ["order_status", "confirmation_id"],
            "classification": {
                "department": "CUSTOMER_SERVICE",
                "sensitivity_level": "LOW",
                "compliance_tags": ["INTERNAL_USE"],
            },
            "options": {
                "max_retries": 2,
                "global_timeout_ms": 45000,
                "screenshot_level": "on_fail",
                "record_video": "retain-on-failure",
            },
            "fallback_blueprint_id": "blueprints/BP_PIZZA_ORDER_FALLBACK",
            "actions": {
                "init": [
                    {
                        "name": "goto_pizza_page",
                        "action_id": "actions/ACT_NAVIGATE",
                    }
                ],
                "process": [
                    {
                        "name": "select_options_and_submit",
                        "action_id": "actions/ACT_SUBMIT_PIZZA_ORDER",
                        "stage": 1,
                        "data_mapping": {
                            "customer_name": "{{ inputs.customer_name }}",
                            "phone": "{{ inputs.phone }}",
                        },
                        "on_error": {"business_error": "STOP"},
                    }
                ],
                "end": [
                    {
                        "name": "log_order_completion",
                        "action_id": "actions/ACT_LOG_RESULT",
                    }
                ],
            },
            "assertions": [
                {
                    "that": ['outputs.order_status == "SUCCESS"'],
                    "fail_msg": "Pizza order process did not succeed",
                }
            ],
        }
        bp = BlueprintSchema(**bp_data)
        assert bp.blueprint_id == "blueprints/BP_PIZZA_ORDER"
        assert len(bp.actions.init) == 1
        assert len(bp.actions.process) == 1
        assert len(bp.actions.end) == 1
        assert bp.fallback_blueprint_id == "blueprints/BP_PIZZA_ORDER_FALLBACK"
        assert bp.classification.department == "CUSTOMER_SERVICE"

    def test_step_name_must_be_valid_python_identifier(self):
        # 1. Có khoảng trắng
        with pytest.raises(ValidationError) as exc1:
            BlueprintActionStep(
                name="step with space",
                action_id="actions/test",
            )
        assert "không phải là tên biến Python hợp lệ" in str(exc1.value)

        # 2. Có dấu gạch ngang
        with pytest.raises(ValidationError) as exc2:
            BlueprintActionStep(
                name="step-with-hyphen",
                action_id="actions/test",
            )
        assert "không phải là tên biến Python hợp lệ" in str(exc2.value)

        # 3. Bắt đầu bằng số
        with pytest.raises(ValidationError) as exc3:
            BlueprintActionStep(
                name="1st_step",
                action_id="actions/test",
            )
        assert "không phải là tên biến Python hợp lệ" in str(exc3.value)

        # 4. Trùng từ khóa Python (keyword)
        with pytest.raises(ValidationError) as exc4:
            BlueprintActionStep(
                name="class",
                action_id="actions/test",
            )
        assert "trùng với từ khóa dành riêng của Python" in str(exc4.value)

        # 5. Dunder name
        with pytest.raises(ValidationError) as exc5:
            BlueprintActionStep(
                name="__init__",
                action_id="actions/test",
            )
        assert "không được bắt đầu bằng ký tự '__'" in str(exc5.value)

    def test_compensate_name_must_be_valid_python_identifier(self):
        with pytest.raises(ValidationError) as exc:
            CompensateConfig(
                name="invalid-comp-name",
                action_id="actions/cleanup",
            )
        assert "không phải là tên biến Python hợp lệ" in str(exc.value)

    def test_duplicate_step_names_across_sections_forbidden(self):
        # process và init trùng tên bước
        with pytest.raises(ValidationError) as exc1:
            BlueprintActions(
                init=[BlueprintActionStep(name="shared_step_name", action_id="actions/init_act")],
                process=[BlueprintActionStep(name="shared_step_name", action_id="actions/process_act")],
            )
        assert "LỖI TRÙNG TÊN BƯỚC" in str(exc1.value)
        assert "shared_step_name" in str(exc1.value)

        # process và compensate trùng tên bước
        with pytest.raises(ValidationError) as exc2:
            BlueprintActions(
                process=[
                    BlueprintActionStep(
                        name="my_step",
                        action_id="actions/act1",
                        compensate=CompensateConfig(
                            name="my_step",
                            action_id="actions/act2",
                        ),
                    )
                ]
            )
        assert "LỖI TRÙNG TÊN BƯỚC" in str(exc2.value)
        assert "my_step" in str(exc2.value)

    def test_expression_syntax_and_command_injection_validation(self):
        # Cú pháp biểu thức lỗi (SyntaxError)
        with pytest.raises(ValidationError) as exc1:
            BlueprintActionStep(
                name="test_step",
                action_id="actions/test",
                when=["inputs.value =="],
            )
        assert "LỖI CÚ PHÁP BIỂU THỨC" in str(exc1.value)

        # Cố tình truy cập dunder attribute (__class__) để bypass sandbox
        with pytest.raises(ValidationError) as exc2:
            BlueprintActionStep(
                name="test_step",
                action_id="actions/test",
                when=['"".__class__.__mro__[1]'],
            )
        assert "LỖI BẢO MẬT" in str(exc2.value)
        assert "__class__" in str(exc2.value)

        # Lệnh gọi hàm nguy hiểm (__import__)
        with pytest.raises(ValidationError) as exc3:
            BlueprintActionStep(
                name="test_step",
                action_id="actions/test",
                when=["__import__('os').system('ls')"],
            )
        assert "CẢNH BÁO BẢO MẬT" in str(exc3.value)

