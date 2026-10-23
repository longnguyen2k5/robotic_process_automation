import pytest
from backend.app.domains.compiler.application.template_engine import (
    TemplateEngine,
)


class TestTemplateEngine:
    def test_validate_syntax_valid(self):
        valid_template = "{{ inputs.customer_name }} - {{ inputs.order_id }}"
        assert TemplateEngine.validate_syntax(valid_template) is True

    def test_validate_syntax_invalid_raises_value_error(self):
        # Lỗi cú pháp Jinja: thiếu đóng ngoặc nhọn
        invalid_template = "Hello {{ user_name "
        with pytest.raises(ValueError) as exc:
            TemplateEngine.validate_syntax(invalid_template)
        assert "❌ LỖI CÚ PHÁP JINJA" in str(exc.value)

    def test_inject_variables_primitive_types_no_template(self):
        assert TemplateEngine.inject_variables(12345, {}) == 12345
        assert TemplateEngine.inject_variables(True, {}) is True
        assert TemplateEngine.inject_variables(None, {}) is None
        assert TemplateEngine.inject_variables("static string", {}) == "static string"

    def test_inject_variables_string_rendering_native_types(self):
        variables = {
            "customer_name": "John Doe",
            "timeout": 5000,
            "is_admin": True,
            "price": 24.50,
        }

        # String render
        res_str = TemplateEngine.inject_variables(
            "Hello {{ customer_name }}", variables
        )
        assert res_str == "Hello John Doe"

        # Native integer rendering
        res_int = TemplateEngine.inject_variables("{{ timeout }}", variables)
        assert res_int == 5000
        assert isinstance(res_int, int)

        # Native boolean rendering
        res_bool = TemplateEngine.inject_variables("{{ is_admin }}", variables)
        assert res_bool is True
        assert isinstance(res_bool, bool)

        # Native float rendering
        res_float = TemplateEngine.inject_variables("{{ price }}", variables)
        assert res_float == 24.50
        assert isinstance(res_float, float)

    def test_inject_variables_nested_dict_and_list(self):
        variables = {
            "customer": {"name": "Alex Johnson", "phone": "+1-555-0199"},
            "pizza_size": "Large",
            "toppings": ["Bacon", "Mushroom"],
            "delay_ms": 300,
        }

        raw_data = {
            "action": "fill_order",
            "params": {
                "name": "{{ customer.name }}",
                "phone": "{{ customer.phone }}",
                "size": "{{ pizza_size }}",
                "delay": "{{ delay_ms }}",
            },
            "selected_toppings": [
                "{{ toppings[0] }}",
                "{{ toppings[1] }}",
                "Static Topping",
            ],
        }

        result = TemplateEngine.inject_variables(raw_data, variables)

        assert result["params"]["name"] == "Alex Johnson"
        assert result["params"]["phone"] == "+1-555-0199"
        assert result["params"]["size"] == "Large"
        assert result["params"]["delay"] == 300
        assert isinstance(result["params"]["delay"], int)
        assert result["selected_toppings"] == ["Bacon", "Mushroom", "Static Topping"]

    def test_inject_variables_undefined_raises_value_error(self):
        variables = {"known_var": "exists"}
        raw_data = "{{ unknown_var }}"

        with pytest.raises(ValueError) as exc:
            TemplateEngine.inject_variables(raw_data, variables)

        assert "❌ LỖI NỘI SUY BIẾN" in str(exc.value)
        assert "unknown_var" in str(exc.value)
