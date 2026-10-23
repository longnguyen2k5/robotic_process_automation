import ast
import keyword
import re
from typing import Any

# Pattern for valid Python variable identifier: letter or underscore, followed by alphanumeric or underscores
IDENTIFIER_REGEX = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

# List of dangerous functions / builtins that must never be called in template/step expressions
FORBIDDEN_CALL_NAMES = {
    "eval",
    "exec",
    "compile",
    "open",
    "input",
    "__import__",
    "getattr",
    "setattr",
    "delattr",
    "hasattr",
    "globals",
    "locals",
    "vars",
    "dir",
    "breakpoint",
    "exit",
    "quit",
    "help",
    "system",
    "popen",
    "spawn",
}

# Regex to extract Jinja-style expressions {{ expr }}
JINJA_EXPR_PATTERN = re.compile(r"\{\{\s*(.*?)\s*\}\}")


class ExpressionSecurityVisitor(ast.NodeVisitor):
    """
    AST Visitor to strictly detect and forbid:
    1. Access to private/dunder attributes (e.g. .__class__, .__subclasses__, .__globals__, ._hidden)
    2. Calls to dangerous system functions (eval, exec, open, etc.)
    3. Python language constructs not permitted in pure declarative expressions (e.g., lambda, async, statements)
    """

    def __init__(self, raw_expression: str):
        self.raw_expression = raw_expression
        self.errors: list[str] = []

    def visit_Attribute(self, node: ast.Attribute):
        if node.attr.startswith("_"):
            self.errors.append(
                f"❌ LỖI BẢO MẬT: Không được phép truy cập thuộc tính nội bộ / dunder '{node.attr}' "
                f"trong biểu thức '{self.raw_expression}'."
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        # Check direct call by name (e.g., open('...'), eval('...'))
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
            if func_name in FORBIDDEN_CALL_NAMES or func_name.startswith("_"):
                self.errors.append(
                    f"❌ CẢNH BÁO BẢO MẬT: Lệnh gọi hàm nguy hiểm '{func_name}()' bị cấm "
                    f"trong biểu thức '{self.raw_expression}'."
                )
        # Check call by attribute (e.g. os.system('...'))
        elif isinstance(node.func, ast.Attribute):
            if node.func.attr in FORBIDDEN_CALL_NAMES or node.func.attr.startswith("_"):
                self.errors.append(
                    f"❌ CẢNH BÁO BẢO MẬT: Lệnh gọi hàm nguy hiểm '.{node.func.attr}()' bị cấm "
                    f"trong biểu thức '{self.raw_expression}'."
                )
        self.generic_visit(node)

    def visit_Lambda(self, node: ast.Lambda):
        self.errors.append(
            f"❌ Cú pháp không hợp lệ: Biểu thức Lambda không được phép dùng trong '{self.raw_expression}'."
        )
        self.generic_visit(node)

    def visit_NamedExpr(self, node: ast.NamedExpr):
        # Disallow walrus operator := to avoid assignment side effects
        self.errors.append(
            f"❌ LỖI BẢO MẬT: Phép gán walrus (:=) không được phép dùng trong '{self.raw_expression}'."
        )
        self.generic_visit(node)


class ExpressionValidator:
    @staticmethod
    def validate_identifier(name: str, field_desc: str = "Tên định danh") -> str:
        """
        Validates that a string is a valid Python variable name:
        - Matches ^[a-zA-Z_][a-zA-Z0-9_]*$
        - Not a Python keyword (e.g., 'class', 'import', 'for', 'def', etc.)
        - Does not start with dunder '__'
        """
        if not isinstance(name, str):
            raise ValueError(f"❌ {field_desc} phải là dạng chuỗi (string).")

        trimmed = name.strip()
        if not trimmed:
            raise ValueError(f"❌ {field_desc} không được để trống.")

        if trimmed.startswith("__"):
            raise ValueError(
                f"❌ LỖI ĐỊNH DANH: {field_desc} '{trimmed}' không được bắt đầu bằng ký tự '__' (dunder)."
            )

        if not IDENTIFIER_REGEX.match(trimmed) or not trimmed.isidentifier():
            raise ValueError(
                f"❌ LỖI CÚ PHÁP: {field_desc} '{trimmed}' không phải là tên biến Python hợp lệ. "
                f"Tên chỉ được chứa chữ cái, số và dấu gạch dưới (_), không bắt đầu bằng số và không chứa ký tự đặc biệt/khoảng trắng."
            )

        if keyword.iskeyword(trimmed):
            raise ValueError(
                f"❌ LỖI TỪ KHÓA: {field_desc} '{trimmed}' trùng với từ khóa dành riêng của Python. "
                f"Vui lòng chọn một tên khác."
            )

        return trimmed

    @classmethod
    def validate_expression(cls, expr: str, context_desc: str = "Biểu thức") -> None:
        """
        Validates a single expression for:
        1. Valid Python syntax (ast.parse in 'eval' mode)
        2. Security / Injection safety (no dunder, no forbidden calls)
        """
        if not expr or not isinstance(expr, str):
            return

        trimmed = expr.strip()
        if not trimmed:
            return

        # 1. Parse AST
        try:
            tree = ast.parse(trimmed, mode="eval")
        except SyntaxError as e:
            raise ValueError(
                f"❌ LỖI CÚ PHÁP BIỂU THỨC: {context_desc} '{trimmed}' có lỗi syntax tại ký tự {e.offset}: {e.msg}"
            ) from e
        except Exception as e:
            raise ValueError(
                f"❌ LỖI CÚ PHÁP BIỂU THỨC: Không thể phân tích {context_desc} '{trimmed}': {e!s}"
            ) from e

        # 2. Security visitor traversal
        visitor = ExpressionSecurityVisitor(trimmed)
        visitor.visit(tree)

        if visitor.errors:
            raise ValueError("\n".join(visitor.errors))

    @classmethod
    def validate_expression_list(
        cls, expr_list: list[str] | None, context_desc: str = "Biểu thức"
    ) -> None:
        if not expr_list:
            return
        for i, expr in enumerate(expr_list):
            cls.validate_expression(expr, context_desc=f"{context_desc} #{i+1}")

    @classmethod
    def extract_and_validate_template_string(
        cls, template_val: Any, context_desc: str = "Template"
    ) -> None:
        """
        If value is a template string containing {{ expr }}, validates all expressions within it.
        If value is a dict or list, recursively checks its contents.
        """
        if isinstance(template_val, str):
            matches = JINJA_EXPR_PATTERN.findall(template_val)
            for expr in matches:
                cls.validate_expression(expr, context_desc=f"{context_desc} ('{expr}')")
        elif isinstance(template_val, dict):
            for k, v in template_val.items():
                cls.extract_and_validate_template_string(v, context_desc=f"{context_desc}.{k}")
        elif isinstance(template_val, list):
            for i, item in enumerate(template_val):
                cls.extract_and_validate_template_string(item, context_desc=f"{context_desc}[{i}]")
