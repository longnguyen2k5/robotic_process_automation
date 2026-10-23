from typing import Annotated, Literal

from backend.app.domains.compiler.domain.schemas.steps.common.target_primitives import (
    ImageSelector,
    OcrSelector,
)
from pydantic import BaseModel, ConfigDict, Field, model_validator

# ============================================================================
# 1. PROTOCOL NODES (Từng mắt xích trên đường dẫn phả hệ)
# ============================================================================


class UiaNode(BaseModel):
    """
    Node định vị trong cây Windows UI Automation (UIA - pywinauto backend='uia').
    Thường dùng cho: WPF, WinUI, WinForms hiện đại, Electron, Chromium desktop app.
    """

    model_config = ConfigDict(extra="forbid")

    automation_id: str | None = Field(
        None, description="AutomationId (UIA) - định danh duy nhất ổn định nhất"
    )
    control_type: str | None = Field(
        None,
        description="Loại control UIA (vd: 'Button', 'Edit', 'ComboBox', 'Window', 'Pane', 'List', 'TreeItem'...).",
    )
    class_name: str | None = Field(
        None,
        description="Tên Windows Class của control (vd: 'TextBox', 'WindowsForms10.Window...')",
    )
    name: str | None = Field(
        None, description="Tên / Tiêu đề / Text hiển thị của control"
    )
    index: int | None = Field(
        None,
        description="Chỉ mục thứ tự (0-based) khi có nhiều control trùng thuộc tính nhận diện",
    )

    @model_validator(mode="after")
    def validate_has_identifier(self) -> "UiaNode":
        if not any([self.automation_id, self.control_type, self.class_name, self.name]):
            raise ValueError(
                "❌ Mỗi UiaNode trong 'path' bắt buộc phải có ít nhất một thuộc tính định danh: "
                "'automation_id', 'control_type', 'class_name', hoặc 'name'."
            )
        return self


class HwndNode(BaseModel):
    """
    Node định vị trong cây Windows Native API (HWND - pywinauto backend='win32').
    Thường dùng cho: Ứng dụng Win32 C/C++, Delphi, VB6, MFC, Dialog hộp thoại Windows cũ.
    """

    model_config = ConfigDict(extra="forbid")

    class_name: str | None = Field(
        None,
        description="Tên Windows Class (vd: 'Button', 'Edit', 'Static', '#32770', 'AfxWnd42'...).",
    )
    title: str | None = Field(
        None, description="Window Text / Title của window hoặc control"
    )
    control_id: int | None = Field(
        None, description="Control ID số nguyên của dialog item (vd: 1001, 1002)"
    )
    name: str | None = Field(None, description="Alias hoặc text hiển thị của control")
    index: int | None = Field(
        None,
        description="Chỉ mục thứ tự (0-based) khi có nhiều control trùng khớp",
    )

    @model_validator(mode="after")
    def validate_has_identifier(self) -> "HwndNode":
        if not any(
            [self.class_name, self.title, self.name, self.control_id is not None]
        ):
            raise ValueError(
                "❌ Mỗi HwndNode trong 'path' bắt buộc phải có ít nhất một thuộc tính định danh: "
                "'class_name', 'title', 'name', hoặc 'control_id'."
            )
        return self


class JavaNode(BaseModel):
    """
    Node định vị trong cây Accessibility của Java Access Bridge (JAB / JABWrapper).
    Thường dùng cho: Ứng dụng Java Swing, AWT, Oracle Forms, SAP GUI Java version.
    """

    model_config = ConfigDict(extra="forbid")

    role: str | None = Field(
        None,
        description="Accessible Role trong Java (vd: 'push button', 'text', 'combo box', 'panel', 'frame', 'dialog'...).",
    )
    name: str | None = Field(
        None, description="Accessible Name hiển thị của component Java"
    )
    index_in_parent: int | None = Field(
        None,
        description="Chỉ mục con thứ tự trong container cha (0-based)",
    )
    index: int | None = Field(
        None,
        description="Chỉ mục thứ tự khi có nhiều control trùng khớp",
    )

    @model_validator(mode="after")
    def validate_has_identifier(self) -> "JavaNode":
        if not any([self.role, self.name, self.index_in_parent is not None]):
            raise ValueError(
                "❌ Mỗi JavaNode trong 'path' bắt buộc phải có ít nhất một thuộc tính định danh: "
                "'role', 'name', hoặc 'index_in_parent'."
            )
        return self


# ============================================================================
# 2. PROTOCOL SELECTORS (Theo từng Engine, path là list các Node)
# ============================================================================


class UiaProtocolSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: Literal["uia"] = Field(
        default="uia",
        description="Giao thức UI Automation",
    )
    path: list[UiaNode] = Field(
        ...,
        min_length=1,
        description="Đường dẫn phả hệ (danh sách các UiaNode) từ cửa sổ gốc/container đến phần tử đích",
    )


class HwndProtocolSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: Literal["hwnd", "win32"] = Field(
        default="hwnd",
        description="Giao thức Windows Native HWND / Win32",
    )
    path: list[HwndNode] = Field(
        ...,
        min_length=1,
        description="Đường dẫn phả hệ (danh sách các HwndNode) từ cửa sổ gốc/container đến phần tử đích",
    )


class JavaProtocolSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: Literal["java", "jab"] = Field(
        default="java",
        description="Giao thức Java Access Bridge (JAB)",
    )
    path: list[JavaNode] = Field(
        ...,
        min_length=1,
        description="Đường dẫn phả hệ (danh sách các JavaNode) từ cửa sổ gốc/container đến phần tử đích",
    )


# Discriminated Union cho Protocol Selector dựa trên `engine`
AppProtocolSelector = Annotated[
    UiaProtocolSelector | HwndProtocolSelector | JavaProtocolSelector,
    Field(discriminator="engine"),
]


# ============================================================================
# 3. APP TARGET
# ============================================================================


class AppTarget(BaseModel):
    """
    Schema định nghĩa một phần tử Desktop App lưu trữ dưới dạng File (YAML/JSON)
    trong thư mục inventory của GitOps repo.
    """

    model_config = ConfigDict(extra="forbid")

    target_id: str = Field(
        ...,
        min_length=1,
        description="Đường dẫn hoặc mã định danh của file target trong GitOps repo (vd: 'domains/sap/inventory/targets/BTN_LOGIN')",
    )
    name: str | None = Field(None, description="Tên gợi nhớ của control")
    description: str | None = Field(None, description="Mô tả mục đích phần tử")

    # Structural: Tìm kiếm trên cây đối tượng ứng dụng
    protocol: AppProtocolSelector | None = Field(
        None, description="Định vị qua giao thức UIA / HWND / Java"
    )

    # Visual (Cấp độ OS): Tìm kiếm hình ảnh / chữ trên màn hình
    image: ImageSelector | None = Field(
        None, description="Định vị qua ảnh mẫu OpenCV trên màn hình"
    )
    ocr: OcrSelector | None = Field(
        None, description="Định vị qua nhận diện chữ OCR trên màn hình"
    )

    search_order: list[Literal["protocol", "image", "ocr"]] = Field(
        default=["protocol", "image", "ocr"],
        description="Thứ tự ưu tiên fallback khi tìm kiếm phần tử",
    )
    timeout_ms: int = Field(5000, description="Thời gian chờ tìm kiếm (ms)")

    @model_validator(mode="after")
    def validate_has_at_least_one_mechanism(self) -> "AppTarget":
        if self.protocol is None and self.image is None and self.ocr is None:
            raise ValueError(
                f"❌ AppTarget '{self.target_id}' bắt buộc phải định nghĩa ít nhất một cơ chế: 'protocol', 'image', hoặc 'ocr'."
            )
        return self
