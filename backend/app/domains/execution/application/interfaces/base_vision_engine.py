from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image


class BaseVisionEngine(ABC):
    """Interface cho các engine xử lý Computer Vision (Template Matching, OCR)."""

    @abstractmethod
    async def find_template(
        self,
        screen_image: Image.Image | Path,
        template_image: Image.Image | Path,
        confidence: float = 0.8,
    ) -> tuple[int, int] | None:
        """Tìm ảnh mẫu trên màn hình, trả về tọa độ trung tâm (X, Y) hoặc None."""

    @abstractmethod
    async def find_text(
        self,
        screen_image: Image.Image | Path,
        target_text: str,
        exact_match: bool = False,
    ) -> tuple[int, int] | None:
        """Tìm chữ trên màn hình bằng OCR, trả về tọa độ trung tâm (X, Y) hoặc None."""
