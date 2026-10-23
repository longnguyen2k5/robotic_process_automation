import pytest
from pydantic import TypeAdapter, ValidationError

from backend.app.domains.compiler.domain.schemas.steps.common.target_primitives import (
    ImageSelector,
    OcrSelector,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    ClickStep,
    FillStep,
    StepSchema,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_locator import (
    ElementNode,
    PhysicalTraits,
    TextTraits,
    WebLocatorStrategy,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import WebTarget


@pytest.fixture
def step_adapter():
    return TypeAdapter(StepSchema)


class TestWebTargetSchema:
    def test_web_target_with_dom(self):
        target = WebTarget(
            dom=WebLocatorStrategy(
                target=ElementNode(
                    physical=PhysicalTraits(tag_name="button"),
                    text=TextTraits(exact_match="Submit"),
                )
            )
        )
        assert target.dom is not None
        assert target.dom.target.physical.tag_name == "button"
        assert target.image is None
        assert target.ocr is None

    def test_web_target_with_image_and_ocr(self):
        target = WebTarget(
            image=ImageSelector(
                template_image_path="domains/web/inventory/assets/captcha.png",
                confidence=0.9,
            ),
            ocr=OcrSelector(text="I am not a robot"),
        )
        assert target.dom is None
        assert target.image is not None
        assert target.ocr is not None

    def test_web_target_requires_at_least_one_selector(self):
        with pytest.raises(ValidationError) as exc:
            WebTarget()
        assert "WebTarget bắt buộc phải cấu hình ít nhất một cơ chế" in str(exc.value)

    def test_web_target_metadata_and_search_order(self):
        target = WebTarget(
            target_id="domains/pizza/inventory/targets/BTN_SUBMIT",
            name="Submit Order Button",
            description="Button to submit order in pizza store",
            search_order=["dom", "image"],
            timeout_ms=8000,
            dom=WebLocatorStrategy(
                target=ElementNode(
                    physical=PhysicalTraits(tag_name="button"),
                    text=TextTraits(exact_match="Submit"),
                )
            ),
        )
        assert target.target_id == "domains/pizza/inventory/targets/BTN_SUBMIT"
        assert target.name == "Submit Order Button"
        assert target.search_order == ["dom", "image"]
        assert target.timeout_ms == 8000

    def test_web_target_extra_fields_forbidden(self):
        with pytest.raises(ValidationError):
            WebTarget(
                dom=WebLocatorStrategy(
                    target=ElementNode(physical=PhysicalTraits(tag_name="button"))
                ),
                unexpected_field="invalid",
            )

    def test_click_step_with_inventory_target(self, step_adapter):
        data = {
            "type": "click",
            "step_id": "domains/pizza/steps/STEP_CLICK_SUBMIT",
            "scope": "web_main",
            "target": "domains/pizza/inventory/targets/BTN_ORDER_NOW",
            "timeout_ms": 6000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, ClickStep)
        assert step.scope == "web_main"
        assert step.target == "domains/pizza/inventory/targets/BTN_ORDER_NOW"

    def test_click_step_with_inline_target_rejected(self, step_adapter):
        data = {
            "type": "click",
            "step_id": "domains/pizza/steps/STEP_CLICK_SUBMIT",
            "scope": "web_main",
            "target": {
                "dom": {
                    "target": {
                        "physical": {"tag_name": "button"},
                        "text": {"exact_match": "Order Now"},
                    }
                }
            },
            "timeout_ms": 6000,
        }
        with pytest.raises(ValidationError):
            step_adapter.validate_python(data)

    def test_click_step_without_target_raises_error(self, step_adapter):
        data = {
            "type": "click",
            "step_id": "domains/pizza/steps/STEP_LEGACY_CLICK",
            "scope": "web_main",
            "locator_strategy": {
                "target": {
                    "physical": {"tag_name": "input"},
                    "text": {"exact_match": "Save"},
                }
            },
        }
        with pytest.raises(ValidationError) as exc:
            step_adapter.validate_python(data)
        assert "target" in str(exc.value)

    def test_fill_step_with_inventory_target(self, step_adapter):
        data = {
            "type": "fill",
            "step_id": "domains/web/steps/STEP_FILL_CANVAS",
            "scope": "web_main",
            "target": "domains/web/inventory/targets/CANVAS_INPUT",
            "input_value": "hello_world",
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, FillStep)
        assert step.scope == "web_main"
        assert step.target == "domains/web/inventory/targets/CANVAS_INPUT"
        assert step.input_value == "hello_world"
