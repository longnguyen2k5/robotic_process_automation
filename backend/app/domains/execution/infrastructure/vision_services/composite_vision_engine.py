from pathlib import Path
from PIL import Image

from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.infrastructure.vision_services.ocr_engine import (
    OCREngine,
)
from backend.app.domains.execution.infrastructure.vision_services.opencv_engine import (
    OpenCVEngine,
)


class CompositeVisionEngine(BaseVisionEngine):
    """
    Hợp nhất OpenCVEngine (Template Matching) và OCREngine (Text Recognition)
    thành một bộ máy xử lý thị giác toàn diện (All-in-one Vision Engine).
    """

    def __init__(
        self,
        opencv_engine: OpenCVEngine | None = None,
        ocr_engine: OCREngine | None = None,
    ):
        self.opencv_engine = opencv_engine or OpenCVEngine()
        self.ocr_engine = ocr_engine or OCREngine()

    async def find_template(
        self,
        screen_image: Image.Image | Path,
        template_image: Image.Image | Path,
        confidence: float = 0.8,
    ) -> tuple[int, int] | None:
        return await self.opencv_engine.find_template(
            screen_image=screen_image,
            template_image=template_image,
            confidence=confidence,
        )

    async def find_text(
        self,
        screen_image: Image.Image | Path,
        target_text: str,
        exact_match: bool = False,
    ) -> tuple[int, int] | None:
        return await self.ocr_engine.find_text(
            screen_image=screen_image,
            target_text=target_text,
            exact_match=exact_match,
        )
