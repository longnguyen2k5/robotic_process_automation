from typing import Any

from jinja2 import StrictUndefined
from jinja2.exceptions import TemplateSyntaxError, UndefinedError
from jinja2.nativetypes import NativeEnvironment


class TemplateEngine:
    _env = NativeEnvironment(undefined=StrictUndefined)

    @classmethod
    def validate_syntax(cls, template_str: str) -> bool:
        """
        Kiểm tra file cấu hình (YAML/JSON dạng chuỗi) xem có bị viết sai
        cú pháp Jinja không (Vd: thiếu ngoặc, sai vòng lặp).
        """
        try:
            cls._env.parse(template_str)
            return True
        except TemplateSyntaxError as e:
            # Bắn lỗi rõ ràng kèm số dòng để API trả về cho Frontend hiển thị
            raise ValueError(f"❌ LỖI CÚ PHÁP JINJA tại dòng {e.lineno}: {e.message}")

    @classmethod
    def inject_variables(cls, raw_data: Any, variables: dict[str, Any]) -> Any:
        if isinstance(raw_data, str):
            if "{{" in raw_data or "{%" in raw_data:
                try:
                    template = cls._env.from_string(raw_data)
                    # Nhờ NativeEnvironment, nếu render ra số 5000, nó trả về kiểu int chứ không phải "5000"
                    result = template.render(**variables)
                    if isinstance(result, StrictUndefined):
                        # Ép trigger lỗi nếu kết quả là StrictUndefined
                        str(result)
                    return result
                except UndefinedError as e:
                    raise ValueError(
                        f"❌ LỖI NỘI SUY BIẾN: {e!s}. "
                        f"Vui lòng kiểm tra lại chính tả hoặc đảm bảo biến đã được export."
                    )
            return raw_data

        if isinstance(raw_data, dict):
            return {
                key: cls.inject_variables(value, variables)
                for key, value in raw_data.items()
            }

        if isinstance(raw_data, list):
            return [cls.inject_variables(item, variables) for item in raw_data]

        return raw_data
