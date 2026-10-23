import logging

from backend.app.core.utils import DotDict
from backend.app.domains.compiler.application.expression_validator import (
    ExpressionValidator,
)
from simpleeval import DEFAULT_FUNCTIONS, DEFAULT_OPERATORS, SimpleEval

logger = logging.getLogger(__name__)


class SafeSimpleEval(SimpleEval):
    """
    Evaluator an toàn kế thừa SimpleEval:
    - Chặn đứng mọi truy cập thuộc tính dunder/private (_ hoặc __).
    - Ngăn chặn sandbox escape qua .__class__, .__bases__, v.v.
    """

    def _eval_attribute(self, node):
        if node.attr.startswith("_"):
            raise AttributeError(
                f"❌ LỖI BẢO MẬT: Truy cập thuộc tính riêng tư/dunder '{node.attr}' bị từ chối."
            )
        return super()._eval_attribute(node)


class ExpressionEvaluator:
    @classmethod
    def _create_evaluator(cls, names: DotDict) -> SafeSimpleEval:
        funcs = DEFAULT_FUNCTIONS.copy()
        funcs["len"] = len
        funcs["bool"] = bool
        evaluator = SafeSimpleEval(
            operators=DEFAULT_OPERATORS,
            functions=funcs,
            names=names,
        )
        return evaluator

    @classmethod
    def evaluate(cls, conditions: list[str] | None, context: dict) -> bool:
        if not conditions:
            return True

        dot_context = DotDict(context)
        evaluator = cls._create_evaluator(dot_context)

        for condition in conditions:
            try:
                # Kiểm tra tĩnh tính an toàn trước khi thực thi
                ExpressionValidator.validate_expression(condition, "Điều kiện when")
                result = evaluator.eval(condition)
                if not result:
                    return False

            except AttributeError as e:
                # Lỗi khi cố truy cập một biến không tồn tại (vd: step_data.invalid_key)
                logger.error(f"Lỗi truy cập biến trong '{condition}': {e!s}")
                return False

            except Exception as e:
                # Các lỗi cú pháp (SyntaxError) hoặc tính toán khác
                logger.error(f"Lỗi cú pháp/bảo mật biểu thức '{condition}': {e!s}")
                return False

        return True

    @classmethod
    def resolve_loop_expression(
        cls, loop_expression: str | list | None, context: dict
    ) -> list:
        """Đánh giá biểu thức vòng lặp (Trả về mảng List)"""
        if loop_expression is None:
            return []

        if isinstance(loop_expression, list):
            return loop_expression

        if isinstance(loop_expression, str):
            dot_context = DotDict(context)
            evaluator = cls._create_evaluator(dot_context)
            try:
                ExpressionValidator.validate_expression(
                    loop_expression, "Biểu thức vòng lặp"
                )
                result = evaluator.eval(loop_expression)

                if isinstance(result, list):
                    return result
                elif result is None:
                    return []
                else:
                    return [result]

            except Exception as e:
                logger.error(f"Lỗi resolve_loop_expression '{loop_expression}': {e!s}")
                return []

        return []

