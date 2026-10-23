from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.domains.compiler.domain.schemas.steps.common.common_steps import (
    BaseStep,
    ClipboardStep,
    ForceInteractionMixin,
    SleepStep,
    TimeoutMixin,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import WebTarget

# ==========================================
# 1. BASE UI STEP (Web)
# ==========================================


class WebUIStepBase(BaseStep):
    """Base cho các Step Web có tương tác với phần tử UI (BẮT BUỘC THAM CHIẾU TỪ INVENTORY)"""

    target: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Đường dẫn tham chiếu file WebTarget trong thư mục inventory của GitOps repo (vd: 'domains/pizza/inventory/targets/BTN_SUBMIT')",
    )
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope đại diện cho tab/trình duyệt cần tác động",
    )


# ==========================================
# 2. BROWSER & NAVIGATION STEPS (Điều hướng)
# ==========================================


class GotoStep(BaseStep, TimeoutMixin):
    type: Literal["goto"] = "goto"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần điều hướng",
    )
    target_url: str = Field(..., description="URL đích để điều hướng đến")
    wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = Field(
        default="domcontentloaded",
        description="Sự kiện chờ khi điều hướng",
    )


class GobackStep(BaseStep, TimeoutMixin):
    type: Literal["goback"] = "goback"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần quay lại",
    )
    num_steps: int = Field(1, description="Số bước quay lại (mặc định là 1)")


class WaitForUrlStep(BaseStep, TimeoutMixin):
    type: Literal["wait_for_url"] = "wait_for_url"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần chờ URL",
    )
    url_pattern: str = Field(
        ..., description=r"Đoạn URL hoặc Regex cần chờ. Vd: '**/dashboard**'"
    )


class WaitForTabStep(BaseStep, TimeoutMixin):
    """Chờ một tab mới xuất hiện trong trình duyệt và gán scope mới để làm việc"""

    type: Literal["wait_for_tab"] = "wait_for_tab"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope của browser/tab cha đang theo dõi sự kiện",
    )
    assign_scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope mới được gán cho tab mới xuất hiện",
    )
    url_pattern: str | None = Field(
        None,
        description="Đoạn URL hoặc regex URL cần chờ (hỗ trợ Jinja2)",
    )
    title_pattern: str | None = Field(
        None,
        description="Mẫu regex tiêu đề tab cần chờ (hỗ trợ Jinja2)",
    )


class AttachWebStep(BaseStep, TimeoutMixin):
    """Đính kèm Playwright vào một cửa sổ trình duyệt Chromium/Chrome đang mở"""

    type: Literal["attach_web"] = "attach_web"
    scope: str | None = Field(
        None,
        description="Tùy chọn: Tên scope ứng dụng Desktop của trình duyệt (vd: 'chrome_app')",
    )
    assign_scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope mới được gán cho tab trình duyệt kết nối",
    )
    port: int = Field(
        default=9222,
        description="Cổng gỡ lỗi trình duyệt (mặc định 9222)",
    )
    cdp_url: str | None = Field(
        default=None,
        description="URL endpoint gỡ lỗi nếu có (vd: 'http://127.0.0.1:9222')",
    )
    user_data_dir: str | None = Field(
        default=None,
        description="Thư mục profile để tự giải quyết cổng gỡ lỗi từ DevToolsActivePort",
    )


# ==========================================
# 3. INTERACTION STEPS (Tương tác vật lý)
# ==========================================


class ClickStep(WebUIStepBase, TimeoutMixin, ForceInteractionMixin):
    type: Literal["click"] = "click"


class HoverStep(WebUIStepBase, TimeoutMixin, ForceInteractionMixin):
    type: Literal["hover"] = "hover"


class FillStep(WebUIStepBase, TimeoutMixin, ForceInteractionMixin):
    type: Literal["fill"] = "fill"
    input_value: str = Field(..., description="Giá trị cần điền vào phần tử UI")
    typing_delay_ms: int = Field(
        0, description="Thời gian trễ giữa các lần gõ ký tự (ms) - 0 = fill nhanh"
    )

    @field_validator("input_value", mode="before")
    @classmethod
    def coerce_input_value_to_str(cls, v: Any) -> str:
        if v is not None and not isinstance(v, str):
            return str(v)
        return v


class SelectStep(WebUIStepBase, TimeoutMixin, ForceInteractionMixin):
    type: Literal["select"] = "select"
    option_value: str = Field(..., description="Giá trị của tùy chọn cần chọn")

    @field_validator("option_value", mode="before")
    @classmethod
    def coerce_option_value_to_str(cls, v: Any) -> str:
        if v is not None and not isinstance(v, str):
            return str(v)
        return v


class KeyPressStep(BaseStep, TimeoutMixin, ForceInteractionMixin):
    type: Literal["keypress"] = "keypress"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần gửi phím",
    )
    target: str | None = Field(
        None, description="Optional target ID/đường dẫn để focus trước khi bấm phím"
    )
    keys: list[str] = Field(..., description="Vd: ['Escape', 'Enter', 'Control+A']")
    delay_between_keys_ms: int = Field(
        100, description="Thời gian trễ giữa các lần bấm phím"
    )


# ==========================================
# 4. EXTRACTION STEPS (Cào dữ liệu)
# ==========================================


class ExtractTarget(BaseModel):
    target_type: Literal["text", "attribute"] = Field(...)
    attribute_name: str | None = Field(None)


class ExtractStep(WebUIStepBase, TimeoutMixin):
    type: Literal["extract"] = "extract"
    extract_target: ExtractTarget = Field(...)


class ExtractListStep(WebUIStepBase, TimeoutMixin):
    type: Literal["extract_list"] = "extract_list"
    extract_target: ExtractTarget = Field(...)
    allow_empty: bool = Field(
        default=True,
        description="Nếu True: Trả về [] thay vì báo lỗi khi không có phần tử.",
    )


class WaitForElementStep(WebUIStepBase, TimeoutMixin):
    type: Literal["wait_for_element"] = "wait_for_element"
    state: Literal["visible", "hidden", "attached", "detached"] = Field(
        default="visible"
    )


# ==========================================
# 5. BROWSER STATE & LOGIC STEPS (Trạng thái và logic)
# ==========================================


class ExtractStateTarget(BaseModel):
    state_type: Literal[
        "url", "cookie", "local_storage", "session_storage", "javascript"
    ] = Field(...)
    key_name: str | None = Field(None)
    alias: str = Field(..., description="Tên định danh nội bộ để Action nhận diện")


class ExtractStateStep(BaseStep):
    type: Literal["extract_state"] = "extract_state"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần cào state",
    )
    extract_targets: list[ExtractStateTarget] = Field(...)


class DialogStep(BaseStep):
    type: Literal["dialog"] = "dialog"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần xử lý dialog",
    )
    expected_text: str | None = Field(None)
    response: Literal["accept", "dismiss"] = Field(default="accept")
    prompt_text: str | None = Field(None)
    on_mismatch: Literal["fail", "dismiss_and_fail", "dismiss_and_continue"] = Field(
        default="dismiss_and_fail"
    )


class InterceptorStep(BaseStep):
    type: Literal["interceptor"] = "interceptor"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Scope định danh trình duyệt cần gắn interceptor",
    )
    target: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Đường dẫn tham chiếu file WebTarget trong thư mục inventory",
    )
    behavior: Literal["click", "hide", "remove"] = Field(default="click")
    times: int = Field(default=0, description="Số lần bẫy sập (0 = vô hạn)")


# ==========================================
# 6. WEB STEP UNION
# ==========================================

WebStepSchema = Annotated[
    GotoStep
    | SleepStep
    | GobackStep
    | WaitForUrlStep
    | WaitForTabStep
    | AttachWebStep
    | ClickStep
    | HoverStep
    | FillStep
    | SelectStep
    | ExtractStep
    | ExtractListStep
    | KeyPressStep
    | WaitForElementStep
    | ExtractStateStep
    | ClipboardStep
    | DialogStep
    | InterceptorStep,
    Field(discriminator="type"),
]
