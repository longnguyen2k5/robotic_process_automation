import pytest
from pydantic import TypeAdapter, ValidationError

from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    ClickStep,
    ClipboardStep,
    DialogStep,
    ExtractListStep,
    ExtractStateStep,
    ExtractStep,
    FillStep,
    GobackStep,
    GotoStep,
    HoverStep,
    InterceptorStep,
    KeyPressStep,
    SelectStep,
    SleepStep,
    StepSchema,
    WaitForElementStep,
    WaitForTabStep,
    WaitForUrlStep,
)
from backend.app.domains.compiler.domain.schemas.steps.locator import (
    ElementNode,
    LocatorStrategy,
    PhysicalTraits,
    TextTraits,
)


@pytest.fixture
def step_adapter():
    return TypeAdapter(StepSchema)


@pytest.fixture
def sample_target():
    return "domains/pizza/inventory/targets/SAMPLE_TARGET"


class TestStepSchema:
    def test_goto_step_default_and_custom_timeout(self, step_adapter):
        data = {
            "type": "goto",
            "step_id": "step_goto_pizza_store",
            "scope": "web_main",
            "description": "Navigate to Pizza Express SPA",
            "target_url": "https://pizza.example.com/order",
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, GotoStep)
        assert step.type == "goto"
        assert step.scope == "web_main"
        assert step.target_url == "https://pizza.example.com/order"
        assert step.timeout_ms == 5000  # Default từ TimeoutMixin

        custom_data = {
            "type": "goto",
            "step_id": "step_goto_custom",
            "scope": "web_main",
            "target_url": "https://pizza.example.com/checkout",
            "timeout_ms": 15000,
        }
        custom_step = step_adapter.validate_python(custom_data)
        assert custom_step.timeout_ms == 15000

    def test_sleep_step(self, step_adapter):
        data = {
            "type": "sleep",
            "step_id": "step_sleep_toast",
            "timeout_ms": 3500,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, SleepStep)
        assert step.timeout_ms == 3500

    def test_goback_step_default_and_custom(self, step_adapter):
        step_default = step_adapter.validate_python(
            {
                "type": "goback",
                "step_id": "step_back",
                "scope": "web_main",
            }
        )
        assert isinstance(step_default, GobackStep)
        assert step_default.scope == "web_main"
        assert step_default.num_steps == 1
        assert step_default.timeout_ms == 5000

        step_custom = step_adapter.validate_python(
            {
                "type": "goback",
                "step_id": "step_back_2",
                "scope": "web_main",
                "num_steps": 3,
                "timeout_ms": 8000,
            }
        )
        assert step_custom.num_steps == 3
        assert step_custom.timeout_ms == 8000

    def test_click_step_flat_structure(self, step_adapter, sample_target):
        data = {
            "type": "click",
            "step_id": "step_click_submit",
            "scope": "web_main",
            "description": "Click Submit Order button",
            "target": sample_target,
            "force_interaction": True,
            "timeout_ms": 10000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, ClickStep)
        assert step.scope == "web_main"
        assert step.force_interaction is True
        assert step.timeout_ms == 10000
        assert step.target == sample_target

    def test_web_step_rejects_inline_target_dict(self, step_adapter):
        data = {
            "type": "click",
            "step_id": "step_click_inline",
            "scope": "web_main",
            "target": {"dom": {"target": {"physical": {"tag_name": "button"}}}},
        }
        with pytest.raises(ValidationError):
            step_adapter.validate_python(data)

    def test_web_step_requires_scope(self, step_adapter, sample_target):
        # Thiếu scope bắt buộc phải raise ValidationError
        data = {
            "type": "click",
            "step_id": "step_click_submit",
            "target": sample_target,
        }
        with pytest.raises(ValidationError) as exc:
            step_adapter.validate_python(data)
        assert "scope" in str(exc.value)

    def test_hover_step_flat_defaults(self, step_adapter, sample_target):
        data = {
            "type": "hover",
            "step_id": "step_hover_topping",
            "scope": "web_main",
            "target": sample_target,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, HoverStep)
        assert step.scope == "web_main"
        assert step.force_interaction is False
        assert step.timeout_ms == 5000

    def test_fill_step_flat(self, step_adapter, sample_target):
        data = {
            "type": "fill",
            "step_id": "step_fill_customer_name",
            "scope": "web_main",
            "target": sample_target,
            "input_value": "John Doe",
            "typing_delay_ms": 50,
            "force_interaction": False,
            "timeout_ms": 6000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, FillStep)
        assert step.scope == "web_main"
        assert step.input_value == "John Doe"
        assert step.typing_delay_ms == 50
        assert step.force_interaction is False
        assert step.timeout_ms == 6000

    def test_select_step_flat(self, step_adapter, sample_target):
        data = {
            "type": "select",
            "step_id": "step_select_branch",
            "scope": "web_main",
            "target": sample_target,
            "option_value": "Downtown Branch",
            "force_interaction": True,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, SelectStep)
        assert step.scope == "web_main"
        assert step.option_value == "Downtown Branch"
        assert step.force_interaction is True
        assert step.timeout_ms == 5000

    def test_extract_step_text_and_attribute(self, step_adapter, sample_target):
        # Extract text
        data_text = {
            "type": "extract",
            "step_id": "step_extract_total",
            "scope": "web_main",
            "target": sample_target,
            "extract_target": {"target_type": "text"},
            "timeout_ms": 4000,
        }
        step_text = step_adapter.validate_python(data_text)
        assert isinstance(step_text, ExtractStep)
        assert step_text.scope == "web_main"
        assert step_text.extract_target.target_type == "text"
        assert step_text.extract_target.attribute_name is None
        assert step_text.timeout_ms == 4000

        # Extract attribute
        data_attr = {
            "type": "extract",
            "step_id": "step_extract_val",
            "scope": "web_main",
            "target": sample_target,
            "extract_target": {
                "target_type": "attribute",
                "attribute_name": "data-val",
            },
        }
        step_attr = step_adapter.validate_python(data_attr)
        assert isinstance(step_attr, ExtractStep)
        assert step_attr.scope == "web_main"
        assert step_attr.extract_target.target_type == "attribute"
        assert step_attr.extract_target.attribute_name == "data-val"
        assert step_attr.timeout_ms == 5000

    def test_extract_list_step(self, step_adapter, sample_target):
        data = {
            "type": "extract_list",
            "step_id": "step_extract_toppings_list",
            "scope": "web_main",
            "target": sample_target,
            "extract_target": {"target_type": "text"},
            "allow_empty": False,
            "timeout_ms": 7000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, ExtractListStep)
        assert step.scope == "web_main"
        assert step.allow_empty is False
        assert step.timeout_ms == 7000

    def test_key_press_step_flat(self, step_adapter):
        data = {
            "type": "keypress",
            "step_id": "step_press_enter",
            "scope": "web_main",
            "keys": ["Control+A", "Backspace", "Enter"],
            "delay_between_keys_ms": 200,
            "force_interaction": True,
            "timeout_ms": 3000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, KeyPressStep)
        assert step.scope == "web_main"
        assert step.keys == ["Control+A", "Backspace", "Enter"]
        assert step.delay_between_keys_ms == 200
        assert step.force_interaction is True
        assert step.timeout_ms == 3000

    def test_wait_for_element_step(self, step_adapter, sample_target):
        data = {
            "type": "wait_for_element",
            "step_id": "step_wait_toast_visible",
            "scope": "web_main",
            "target": sample_target,
            "state": "visible",
            "timeout_ms": 10000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, WaitForElementStep)
        assert step.scope == "web_main"
        assert step.state == "visible"
        assert step.timeout_ms == 10000

    def test_wait_for_url_step(self, step_adapter):
        data = {
            "type": "wait_for_url",
            "step_id": "step_wait_success_page",
            "scope": "web_main",
            "url_pattern": "**/order/success**",
            "timeout_ms": 8000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, WaitForUrlStep)
        assert step.scope == "web_main"
        assert step.url_pattern == "**/order/success**"
        assert step.timeout_ms == 8000

    def test_clipboard_step(self, step_adapter):
        data = {
            "type": "clipboard",
            "step_id": "step_copy_code",
            "mode": "write",
            "text_value": "DISCOUNT50",
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, ClipboardStep)
        assert step.mode == "write"
        assert step.text_value == "DISCOUNT50"

    def test_dialog_step(self, step_adapter):
        data = {
            "type": "dialog",
            "step_id": "step_handle_confirm_dialog",
            "scope": "web_main",
            "expected_text": "Are you sure to place order?",
            "response": "accept",
            "prompt_text": None,
            "on_mismatch": "dismiss_and_fail",
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, DialogStep)
        assert step.scope == "web_main"
        assert step.expected_text == "Are you sure to place order?"
        assert step.response == "accept"
        assert step.on_mismatch == "dismiss_and_fail"

    def test_extract_state_step(self, step_adapter):
        data = {
            "type": "extract_state",
            "step_id": "step_extract_storage",
            "scope": "web_main",
            "extract_targets": [
                {
                    "state_type": "local_storage",
                    "key_name": "auth_token",
                    "alias": "token",
                },
                {
                    "state_type": "url",
                    "alias": "current_page_url",
                },
            ],
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, ExtractStateStep)
        assert step.scope == "web_main"
        assert len(step.extract_targets) == 2
        assert step.extract_targets[0].state_type == "local_storage"
        assert step.extract_targets[0].alias == "token"

    def test_interceptor_step(self, step_adapter, sample_target):
        data = {
            "type": "interceptor",
            "step_id": "step_close_cookie_banner",
            "scope": "web_main",
            "target": sample_target,
            "behavior": "click",
            "times": 1,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, InterceptorStep)
        assert step.scope == "web_main"
        assert step.behavior == "click"
        assert step.times == 1

    def test_invalid_step_type_raises_error(self, step_adapter):
        data = {
            "type": "unknown_action_type",
            "step_id": "step_invalid",
        }
        with pytest.raises(ValidationError):
            step_adapter.validate_python(data)

    def test_fill_and_select_step_coerces_number_to_string(
        self, step_adapter, sample_target
    ):
        fill_data = {
            "type": "fill",
            "step_id": "step_fill_phone",
            "scope": "web_main",
            "target": sample_target,
            "input_value": 312313,
        }
        step = step_adapter.validate_python(fill_data)
        assert isinstance(step, FillStep)
        assert step.scope == "web_main"
        assert step.input_value == "312313"
        assert isinstance(step.input_value, str)

        select_data = {
            "type": "select",
            "step_id": "step_select_option",
            "scope": "web_main",
            "target": sample_target,
            "option_value": 999,
        }
        select_step = step_adapter.validate_python(select_data)
        assert isinstance(select_step, SelectStep)
        assert select_step.scope == "web_main"
        assert select_step.option_value == "999"
        assert isinstance(select_step.option_value, str)

    def test_wait_for_tab_step_validation(self, step_adapter):
        data = {
            "type": "wait_for_tab",
            "step_id": "step_wait_new_tab",
            "scope": "portal_browser",
            "assign_scope": "invoice_tab",
            "url_pattern": "**/invoice/**",
            "title_pattern": ".*Invoice.*",
            "timeout_ms": 8000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, WaitForTabStep)
        assert step.scope == "portal_browser"
        assert step.assign_scope == "invoice_tab"
        assert step.url_pattern == "**/invoice/**"
        assert step.title_pattern == ".*Invoice.*"
        assert step.timeout_ms == 8000

    def test_deprecated_web_steps_are_rejected(self, step_adapter):
        for step_type in ["web_attach", "web_switch_tab"]:
            with pytest.raises(ValidationError):
                step_adapter.validate_python({"type": step_type, "step_id": "test"})

