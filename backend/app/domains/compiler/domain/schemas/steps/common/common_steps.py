from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BaseStep(BaseModel):
    """Lớp cơ sở cho toàn bộ các Step trong kịch bản"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    step_id: str = Field(..., description="ID định danh duy nhất của Step để ghi Log")
    description: str | None = Field(None, description="Mô tả Step")


class TimeoutMixin(BaseModel):
    """Mixin cung cấp thuộc tính timeout cho các hành động cần chờ đợi"""

    timeout_ms: int = Field(
        5000, description="Thời gian chờ tối đa (ms) trước khi quăng lỗi Timeout"
    )


class ForceInteractionMixin(BaseModel):
    """Mixin cung cấp quyền ép buộc tương tác vật lý (Bỏ qua check phần tử bị che/ẩn)"""

    force_interaction: bool = Field(
        False, description="Ép buộc tương tác (bỏ qua check phần tử bị che/ẩn)"
    )


class SleepStep(BaseStep):
    """Dừng chờ một khoảng thời gian cố định trước khi thực hiện bước tiếp theo"""

    type: Literal["sleep"] = "sleep"
    timeout_ms: int = Field(
        ...,
        description="Thời gian chờ chính xác (ms)",
    )


class ClipboardStep(BaseStep):
    """Thao tác đọc hoặc ghi dữ liệu Clipboard hệ điều hành"""

    type: Literal["clipboard"] = "clipboard"
    mode: Literal["write", "read"] = Field(..., description="Chế độ đọc hoặc ghi clipboard")
    text_value: str | None = Field(
        None, description="Dữ liệu cần copy vào clipboard (dùng khi mode='write')"
    )

    @field_validator("text_value", mode="before")
    @classmethod
    def coerce_text_value_to_str(cls, v: Any) -> str | None:
        if v is not None and not isinstance(v, str):
            return str(v)
        return v
