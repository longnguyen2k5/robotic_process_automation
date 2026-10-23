import asyncio
import logging
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.domain.exceptions import (
    ExecutorLogicError,
)

logger = logging.getLogger("OCREngine")


class OCREngine(BaseVisionEngine):
    """
    Engine xử lý Optical Character Recognition (OCR) sử dụng PaddleOCR.
    Chạy thuần Python / Deep Learning (DBNet + SVTR), hoàn toàn không phụ thuộc
    vào file thực thi ngoài hay cấu hình PATH của hệ điều hành.
    """

    def __init__(self, lang: str = "en", ocr_client: Any | None = None):
        self.lang = lang
        self._ocr = ocr_client

    def _get_ocr(self) -> Any:
        """Lazy load PaddleOCR model khi cần dùng lần đầu."""
        if self._ocr is None:
            try:
                from paddleocr import PaddleOCR

                self._ocr = PaddleOCR(use_angle_cls=False, lang=self.lang)
            except Exception as e:
                logger.error(f"Khởi tạo PaddleOCR thất bại: {e}")
                raise ExecutorLogicError(
                    message=f"Không thể khởi tạo PaddleOCR: {e}",
                    error_code="OCR_TEXT_NOT_FOUND",
                )
        return self._ocr

    async def find_template(
        self,
        screen_image: Image.Image | Path,
        template_image: Image.Image | Path,
        confidence: float = 0.8,
    ) -> tuple[int, int] | None:
        """OCREngine thuần túy xử lý OCR, find_template trả về None."""
        return None

    async def find_text(
        self,
        screen_image: Image.Image | Path | str,
        target_text: str,
        exact_match: bool = False,
    ) -> tuple[int, int] | None:
        """
        Tìm kiếm đoạn văn bản `target_text` trên ảnh màn hình bằng PaddleOCR.
        Chạy trong ThreadPool để không block async event loop.
        Trả về (center_x, center_y) nếu tìm thấy, ngược lại trả về None.
        """
        if not target_text or not target_text.strip():
            return None

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self._sync_find_text,
            screen_image,
            target_text.strip(),
            exact_match,
        )

    def _sync_find_text(
        self,
        screen_image: Image.Image | Path | str,
        target_text: str,
        exact_match: bool = False,
    ) -> tuple[int, int] | None:
        img_mat = self._to_numpy_image(screen_image)

        try:
            ocr = self._get_ocr()
            results = ocr.ocr(img_mat, cls=False)
        except Exception as e:
            logger.error(f"Lỗi khi thực thi PaddleOCR: {e}")
            return None

        if not results or not results[0]:
            return None

        return self._search_in_paddle_results(results[0], target_text, exact_match)

    def _search_in_paddle_results(
        self,
        line_items: list[Any],
        target_text: str,
        exact_match: bool,
    ) -> tuple[int, int] | None:
        """
        Tìm kiếm `target_text` trong danh sách kết quả của PaddleOCR.
        line_items: danh sách các [box_points, (text, score)].
        """
        clean_target = target_text if exact_match else target_text.lower()

        # 1. Tìm kiếm trong từng bounding box độc lập
        for item in line_items:
            box, text_info = item
            text = text_info[0] if isinstance(text_info, (tuple, list)) else str(text_info)
            if not text:
                continue

            cmp_text = text if exact_match else text.lower()
            is_match = (cmp_text == clean_target) if exact_match else (clean_target in cmp_text)

            if is_match:
                return self._calculate_box_center(box)

        # 2. Tìm kiếm cụm từ trải dài qua các box liên tiếp
        words = clean_target.split()
        if len(words) > 1:
            for i in range(len(line_items)):
                combined_text = ""
                matched_boxes = []
                for j in range(i, len(line_items)):
                    b, t_info = line_items[j]
                    t = t_info[0] if isinstance(t_info, (tuple, list)) else str(t_info)
                    combined_text += (" " if combined_text else "") + (t if exact_match else t.lower())
                    matched_boxes.append(b)

                    if (combined_text == clean_target if exact_match else clean_target in combined_text):
                        # Tính tâm điểm hình học bao trùm toàn bộ cụm box
                        all_xs = [pt[0] for b_pts in matched_boxes for pt in b_pts]
                        all_ys = [pt[1] for b_pts in matched_boxes for pt in b_pts]
                        center_x = int((min(all_xs) + max(all_xs)) / 2)
                        center_y = int((min(all_ys) + max(all_ys)) / 2)
                        return (center_x, center_y)

                    if len(combined_text) > len(clean_target) * 2:
                        break

        return None

    @staticmethod
    def _calculate_box_center(box: list[list[float]]) -> tuple[int, int]:
        """Tính tọa độ trung tâm (center_x, center_y) của bounding box 4 đỉnh."""
        xs = [pt[0] for pt in box]
        ys = [pt[1] for pt in box]
        center_x = int(sum(xs) / len(xs))
        center_y = int(sum(ys) / len(ys))
        return (center_x, center_y)

    def _to_numpy_image(self, image_input: Image.Image | Path | str) -> np.ndarray:
        """Chuyển đổi ảnh input thành numpy array (RGB)."""
        if isinstance(image_input, (str, Path)):
            img_path = Path(image_input).resolve()
            if not img_path.exists():
                raise ExecutorLogicError(
                    message=f"File ảnh màn hình không tồn tại: '{img_path}'",
                    error_code="OCR_TEXT_NOT_FOUND",
                )
            pil_img = Image.open(img_path)
        elif isinstance(image_input, Image.Image):
            pil_img = image_input
        else:
            raise TypeError(f"Loại dữ liệu ảnh không được hỗ trợ cho OCR: {type(image_input)}")

        return np.array(pil_img.convert("RGB"))
