import pytest
from backend.app.domains.compiler.domain.schemas.action import (
    ActionAssertion,
    ActionInterceptor,
    ActionSchema,
    ActionStep,
    LoopControl,
)
from pydantic import ValidationError


class TestActionSchema:
    def test_loop_control_defaults_and_forbid_extra(self):
        lc = LoopControl()
        assert lc.loop_var == "item"
        assert lc.index_var == "loop_index"
        assert lc.delay == 0
        assert lc.until is None
        assert lc.retries is None

        # Forbid extra fields
        with pytest.raises(ValidationError):
            LoopControl(unknown_field=123)

    def test_action_step_valid(self):
        step = ActionStep(
            step_order=1,
            step_id="steps/fill_name.json",
            assign_to="customer_name_result",
            is_commit=False,
            when=["inputs.is_guest == False"],
            failed_when=['"Timeout" in step_error'],
            loop=["topping1", "topping2"],
            loop_control=LoopControl(delay=500, retries=3),
        )
        assert step.step_order == 1
        assert step.step_id == "steps/fill_name.json"
        assert step.assign_to == "customer_name_result"
        assert step.loop_control.delay == 500

    def test_action_step_with_alias(self):
        # with_vars dùng alias 'with'
        data = {
            "step_order": 1,
            "step_id": "steps/fill_name.json",
            "with": {"name_val": "{{ customer_name }}"},
        }
        step = ActionStep(**data)
        assert step.with_vars == {"name_val": "{{ customer_name }}"}

    def test_action_step_path_traversal_validation(self):
        # Chứa '..'
        with pytest.raises(ValidationError) as exc1:
            ActionStep(step_order=1, step_id="../steps/hack.json")
        assert "step_id không được chứa '..'" in str(exc1.value)

        # Bắt đầu bằng '/'
        with pytest.raises(ValidationError) as exc2:
            ActionStep(step_order=1, step_id="/etc/steps/hack.json")
        assert "không được bắt đầu bằng dấu gạch chéo" in str(exc2.value)

        # Bắt đầu bằng '\'
        with pytest.raises(ValidationError) as exc3:
            ActionStep(step_order=1, step_id=r"\windows\steps\hack.json")
        assert "không được bắt đầu bằng dấu gạch chéo" in str(exc3.value)

    def test_action_step_assign_to_namespace_validation(self):
        # Chứa dấu chấm '.'
        with pytest.raises(ValidationError) as exc:
            ActionStep(
                step_order=1,
                step_id="steps/extract_val.json",
                assign_to="global.order_id",
            )
        assert "không được chứa dấu chấm (.)" in str(exc.value)

    def test_action_interceptor_valid_and_forbid_extra(self):
        interceptor = ActionInterceptor(
            step_id="steps/close_discount_popup.json",
            **{"with": {"popup_type": "promo"}},
        )
        assert interceptor.step_id == "steps/close_discount_popup.json"
        assert interceptor.with_vars == {"popup_type": "promo"}

        # Path traversal
        with pytest.raises(ValidationError):
            ActionInterceptor(step_id="../malicious.json")

        # Extra forbid
        with pytest.raises(ValidationError):
            ActionInterceptor(
                step_id="steps/ok.json",
                invalid_extra="bad",
            )

    def test_action_assertion(self):
        assertion = ActionAssertion(
            that=['status == "OK"', "order_total > 0"],
            fail_msg="Order total calculation failed or status is not OK",
        )
        assert len(assertion.that) == 2
        assert assertion.fail_msg is not None

    def test_action_schema_valid_full(self):
        action_data = {
            "action_id": "actions/ACT_SUBMIT_PIZZA_ORDER",
            "description": "Submit pizza order form from sample page",
            "inputs": ["customer_name", "phone", "pizza_size", "toppings"],
            "outputs": ["order_status", "toast_message"],
            "interceptors": [
                {
                    "step_id": "steps/close_ad_modal.json",
                    "with": {"ad_type": "banner"},
                }
            ],
            "steps": [
                {
                    "step_order": 1,
                    "step_id": "steps/fill_customer_info.json",
                    "with": {"name": "{{ inputs.customer_name }}"},
                },
                {
                    "step_order": 2,
                    "step_id": "steps/click_submit_btn.json",
                    "is_commit": True,
                },
            ],
            "assertions": [
                {
                    "that": ['toast_message == "🎉 Order submitted successfully!"'],
                    "fail_msg": "Toast message not matched",
                }
            ],
        }
        action = ActionSchema(**action_data)
        assert action.action_id == "actions/ACT_SUBMIT_PIZZA_ORDER"
        assert len(action.steps) == 2
        assert action.steps[1].is_commit is True
        assert len(action.interceptors) == 1
        assert len(action.assertions) == 1

    def test_action_schema_requires_at_least_one_step(self):
        with pytest.raises(ValidationError):
            ActionSchema(
                action_id="actions/ACT_EMPTY",
                steps=[],
            )

    def test_action_schema_multiple_commit_points_raises_error(self):
        # 2 bước cùng có is_commit=True -> Lỗi
        action_data = {
            "action_id": "actions/ACT_INVALID_COMMITS",
            "steps": [
                {
                    "step_order": 1,
                    "step_id": "steps/click_pay.json",
                    "is_commit": True,
                },
                {
                    "step_order": 2,
                    "step_id": "steps/click_confirm.json",
                    "is_commit": True,
                },
            ],
        }
        with pytest.raises(ValidationError) as exc:
            ActionSchema(**action_data)
        assert "Một Action chỉ được phép có duy nhất 1 điểm Commit" in str(exc.value)
        assert "step_order: [1, 2]" in str(exc.value)
