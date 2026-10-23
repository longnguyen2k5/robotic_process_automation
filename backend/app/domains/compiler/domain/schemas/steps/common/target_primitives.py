from typing import Literal

from pydantic import BaseModel, Field


class RectRegion(BaseModel):
    """Vùng giới hạn tìm kiếm trên màn hình (Region of Interest - ROI)"""

    x: int = Field(..., description="Tọa độ X góc trên bên trái")
    y: int = Field(..., description="Tọa độ Y góc trên bên trái")
    width: int = Field(..., ge=1, description="Chiều rộng vùng quét (pixels)")
    height: int = Field(..., ge=1, description="Chiều cao vùng quét (pixels)")


class ImageSelector(BaseModel):
    """Cấu hình định vị phần tử bằng OpenCV Template Matching trên màn hình OS"""

    template_image_path: str = Field(
        ...,
        description="Đường dẫn tương đối của file ảnh mẫu trong Storage Service (category='assets', vd: 'targets/pizza/btn_submit.png')",
    )
    confidence: float = Field(
        0.85, ge=0.1, le=1.0, description="Độ tương đồng tối thiểu (0.1 - 1.0)"
    )
    grayscale: bool = Field(
        True, description="Chuyển ảnh xám để tăng tốc độ và ổn định màu sắc"
    )
    search_region: RectRegion | None = Field(
        None, description="Vùng tìm kiếm trên màn hình (ROI)"
    )


class OcrSelector(BaseModel):
    """Cấu hình định vị phần tử bằng OCR Text Detection trên màn hình OS"""

    text: str = Field(..., min_length=1, description="Chuỗi ký tự cần nhận diện trên màn hình")
    match_mode: Literal["exact", "contains", "regex", "fuzzy"] = Field(
        default="contains", description="Chế độ so khớp chuỗi chữ"
    )
    language: str = Field(
        default="vie+eng", description="Mã ngôn ngữ nhận diện (vd: 'vie+eng', 'eng')"
    )
    confidence: float = Field(
        0.7, ge=0.1, le=1.0, description="Độ tin cậy OCR tối thiểu (0.1 - 1.0)"
    )
    search_region: RectRegion | None = Field(
        None, description="Vùng quét chữ trên màn hình (ROI)"
    )
