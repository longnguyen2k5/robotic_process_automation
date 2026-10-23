from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.domains.compiler.domain.schemas.steps.common.target_primitives import (
    ImageSelector,
    OcrSelector,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_locator import (
    WebLocatorStrategy,
)


class WebTarget(BaseModel):
    """
    Schema định nghĩa một phần tử Web lưu trữ dưới dạng File (YAML/JSON)
    trong thư mục inventory của GitOps repo.
    """

    model_config = ConfigDict(extra="forbid")

    target_id: str | None = Field(
        None,
        description="Đường dẫn hoặc mã định danh của file target trong GitOps repo (vd: 'domains/pizza/inventory/targets/BTN_SUBMIT')",
    )
    name: str | None = Field(None, description="Tên gợi nhớ của control")
    description: str | None = Field(None, description="Mô tả mục đích của control")

    # Structural: Tìm kiếm trên cây DOM trình duyệt
    dom: WebLocatorStrategy | None = Field(
        None,
        description="Chiến lược DOM / CSS / XPath / Semantic (Hỗ trợ Jinja template)",
    )

    # Visual (Cấp độ Canvas/Màn hình): Tìm kiếm hình ảnh / chữ
    image: ImageSelector | None = Field(
        None,
        description="Chiến lược OpenCV Template Matching trên màn hình",
    )
    ocr: OcrSelector | None = Field(
        None,
        description="Chiến lược nhận diện chữ OCR trên màn hình",
    )

    search_order: list[Literal["dom", "image", "ocr"]] = Field(
        default=["dom", "image", "ocr"],
        description="Thứ tự ưu tiên fallback khi tìm kiếm phần tử",
    )
    timeout_ms: int = Field(5000, description="Thời gian chờ tìm kiếm (ms)")

    @model_validator(mode="after")
    def validate_has_at_least_one_selector(self) -> "WebTarget":
        if self.dom is None and self.image is None and self.ocr is None:
            raise ValueError(
                "❌ WebTarget bắt buộc phải cấu hình ít nhất một cơ chế: 'dom', 'image', hoặc 'ocr'."
            )
        return self
