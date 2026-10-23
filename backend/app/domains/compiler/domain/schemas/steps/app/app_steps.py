from typing import Annotated, Any, Literal

from backend.app.domains.compiler.domain.schemas.steps.common.common_steps import (
    BaseStep,
    ForceInteractionMixin,
    TimeoutMixin,
)
from pydantic import Field, field_validator, model_validator

# ==========================================
# 1. BASE UI STEP (App)
# ==========================================


class AppUIStepBase(BaseStep):
    """
    Lớp cơ sở cho các Step của App:
    BẮT BUỘC dùng target là chuỗi ID/đường dẫn file tham chiếu trong GitOps repo
    và BẮT BUỘC có scope định danh ứng dụng cần tác động.
    """

    target: str = Field(
        ...,
        min_length=1,
        description="Đường dẫn hoặc ID của file AppTarget trong GitOps repo (vd: 'domains/sap/inventory/targets/BTN_LOGIN')",
    )
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope đại diện cho ứng dụng desktop cần tác động",
    )


# ==========================================
# 2. APPLICATION LIFECYCLE & WINDOW STEPS
# ==========================================


class AppLaunchStep(BaseStep, TimeoutMixin):
    """Khởi động ứng dụng Desktop bằng file cấu hình AppLaunchConfig trong GitOps repo"""

    type: Literal["app_launch"] = "app_launch"
    launch_config: str = Field(
        ...,
        min_length=1,
        description="Đường dẫn tham chiếu file AppLaunchConfig trong GitOps repo (vd: 'domains/sap/inventory/launch_configs/SAP_LOGON')",
    )
    assign_scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope mới được gán cho instance ứng dụng này",
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_launch_config(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Cho phép alias 'config_file'
            if "launch_config" not in data and "config_file" in data:
                data["launch_config"] = data.pop("config_file")
            # Cho phép alias 'scope' ánh xạ sang 'assign_scope'
            if "assign_scope" not in data and "scope" in data:
                data["assign_scope"] = data.pop("scope")
        return data


class WaitForWindowStep(BaseStep, TimeoutMixin):
    """Chờ một cửa sổ mới xuất hiện trên Desktop và gán scope mới để làm việc"""

    type: Literal["wait_for_window"] = "wait_for_window"
    assign_scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope mới được gán cho cửa sổ mới xuất hiện",
    )
    title_pattern: str | None = Field(
        None,
        description="Mẫu regex tiêu đề cửa sổ cần tìm kiếm (hỗ trợ Jinja2)",
    )
    scope: str | None = Field(
        None,
        description="Optional: Scope của ứng dụng cha nếu muốn thu hẹp phạm vi tìm kiếm",
    )


# ==========================================
# 3. INTERACTION STEPS (Chuột & Bàn phím)
# ==========================================


class AppClickStep(AppUIStepBase, TimeoutMixin, ForceInteractionMixin):
    """Click chuột vào phần tử Desktop App"""

    type: Literal["app_click"] = "app_click"
    button: Literal["left", "right", "double", "middle"] = Field(
        default="left", description="Loại thao tác click chuột"
    )


class AppHoverStep(AppUIStepBase, TimeoutMixin, ForceInteractionMixin):
    """Rê chuột đến vị trí phần tử Desktop App"""

    type: Literal["app_hover"] = "app_hover"


class AppFillStep(AppUIStepBase, TimeoutMixin, ForceInteractionMixin):
    """Gõ văn bản vào ô nhập liệu của phần mềm Desktop"""

    type: Literal["app_fill"] = "app_fill"
    input_value: str = Field(..., description="Giá trị văn bản cần điền")
    clear_first: bool = Field(
        default=True,
        description="Xóa sạch dữ liệu cũ trong ô nhập liệu trước khi gõ",
    )
    typing_delay_ms: int = Field(
        0, description="Độ trễ giữa các lần gõ ký tự (ms) - 0 = paste nhanh"
    )

    @field_validator("input_value", mode="before")
    @classmethod
    def coerce_input_value_to_str(cls, v: Any) -> str:
        if v is not None and not isinstance(v, str):
            return str(v)
        return v


class AppClearStep(AppUIStepBase, TimeoutMixin, ForceInteractionMixin):
    """Xóa trắng nội dung trong ô nhập liệu Desktop"""

    type: Literal["app_clear"] = "app_clear"


class AppKeyPressStep(BaseStep, TimeoutMixin, ForceInteractionMixin):
    """Gửi phím đơn hoặc tổ hợp phím tắt đến ứng dụng Desktop"""

    type: Literal["app_keypress"] = "app_keypress"
    scope: str = Field(
        ...,
        min_length=1,
        description="Bắt buộc: Tên scope đại diện cho ứng dụng desktop cần gửi phím",
    )
    keys: list[str] = Field(
        ...,
        description="Danh sách phím hoặc tổ hợp phím (vd: ['Escape'], ['Control+S'], ['F5'])",
    )
    target: str | None = Field(
        None,
        description="Optional: Focus vào phần tử cụ thể trước khi gửi phím",
    )
    delay_between_keys_ms: int = Field(
        100, description="Độ trễ giữa các lần bấm phím (ms)"
    )


# ==========================================
# 4. EXTRACTION & WAIT STEPS
# ==========================================


class AppExtractStep(AppUIStepBase, TimeoutMixin):
    """Trích xuất văn bản hoặc giá trị thuộc tính từ phần tử Desktop App"""

    type: Literal["app_extract"] = "app_extract"
    extract_target: Literal["text", "value", "name", "is_checked"] = Field(
        default="text",
        description="Loại dữ liệu cần trích xuất",
    )


class AppWaitForElementStep(AppUIStepBase, TimeoutMixin):
    """Đợi phần tử đạt trạng thái mong muốn trên giao diện Desktop"""

    type: Literal["app_wait_for_element"] = "app_wait_for_element"
    state: Literal["exists", "visible", "hidden", "enabled"] = Field(
        default="visible", description="Trạng thái chờ đợi của phần tử"
    )


# ==========================================
# 5. APP STEP UNION
# ==========================================

AppStepSchema = Annotated[
    AppLaunchStep
    | WaitForWindowStep
    | AppClickStep
    | AppHoverStep
    | AppFillStep
    | AppClearStep
    | AppKeyPressStep
    | AppWaitForElementStep
    | AppExtractStep,
    Field(discriminator="type"),
]
