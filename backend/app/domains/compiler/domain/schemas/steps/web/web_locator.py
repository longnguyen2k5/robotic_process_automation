import logging
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("RPA_GitOps_Compiler")


class PhysicalTraits(BaseModel):
    tag_name: str | None = Field(
        None, description="Tên thẻ HTML (vd: button, input, div)"
    )

    test_id: str | None = Field(
        None, description="[TỐT NHẤT] data-test-id hoặc data-cy. Luôn ưu tiên sử dụng."
    )

    stable_attributes: dict[str, str] = Field(
        default_factory=dict,
        description="CHỈ nhập các thuộc tính không bị sinh ngẫu nhiên (vd: name, type).",
    )

    @field_validator("stable_attributes")
    def warn_dynamic_attributes(cls, attrs):
        suspicious_pattern = re.compile(r"([a-zA-Z0-9]{7,}|j_idt\d+)")
        for key, value in attrs.items():
            if suspicious_pattern.search(value):
                logger.warning(
                    f"⚠️ [CẢNH BÁO LOCATOR]: Thuộc tính {key}='{value}' "
                    f"rất giống chuỗi sinh tự động của Framework (React/Vue/PrimeFaces). "
                    f"Kịch bản có nguy cơ chạy lỗi ở lần sau. Hãy cân nhắc dùng Semantic Locator!"
                )

        return attrs


class SemanticTraits(BaseModel):
    role: str | None = Field(
        None, description="Vai trò của phần tử (vd: button, link, textbox)"
    )

    aria_label: str | None = Field(
        None, description="Giá trị của thuộc tính aria-label"
    )


class TextTraits(BaseModel):
    exact_match: str | None = Field(
        None, description="Văn bản chính xác của phần tử (vd: 'Submit', 'Cancel')"
    )
    must_contain: list[str] = Field(
        default_factory=list, description="Danh sách các chuỗi cần chứa"
    )


class ElementNode(BaseModel):
    physical: PhysicalTraits = Field(
        default_factory=PhysicalTraits, description="Các đặc điểm vật lý của phần tử"
    )
    semantic: SemanticTraits = Field(
        default_factory=SemanticTraits, description="Các đặc điểm ngữ nghĩa của phần tử"
    )
    text: TextTraits = Field(
        default_factory=TextTraits, description="Các đặc điểm văn bản của phần tử"
    )
    index: int | None = Field(
        None,
        description="[CẢNH BÁO LOCATOR]: Chỉ sử dụng khi không thể sử dụng các đặc điểm khác để xác định phần tử. ",
    )


class WebLocatorStrategy(BaseModel):
    iframe_chain: list[ElementNode] = Field(
        default_factory=list,
        description=(
            "Chuỗi Iframe lồng nhau. "
            "Quy tắc xếp: [Iframe ngoài cùng] -> [Iframe con] -> [Iframe cháu]."
        ),
    )

    ancestry_chain: list[ElementNode] = Field(
        default_factory=list,
        description=(
            "Phả hệ các phần tử cha bao bọc mục tiêu. "
            "BẮT BUỘC XẾP THEO THỨ TỰ TỪ NGOÀI VÀO TRONG (Top-Down): \n"
            "Index 0: Thẻ cha ngoài cùng (Cụ tổ) \n"
            "Index 1: Thẻ cha cấp trung gian \n"
            "Index cuối: Thẻ cha ôm sát nhất phần tử target."
        ),
    )

    target: ElementNode = Field(..., description="Phần tử mục tiêu cuối cùng")
