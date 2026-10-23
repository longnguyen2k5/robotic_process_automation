import asyncio
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.domain.exceptions import (
    ExecutorLogicError,
)

logger = logging.getLogger("OpenCVEngine")


class OpenCVEngine(BaseVisionEngine):
    """
    Engine xử lý Computer Vision sử dụng OpenCV (Template Matching).
    Hỗ trợ đối sánh mẫu đa tỷ lệ (Multi-scale template matching) để tìm tọa độ trung tâm (X, Y).
    """

    def __init__(self, default_scales: list[float] | None = None):
        # Mặc định thử tỷ lệ 1.0 trước; nếu không tìm thấy có thể thử các mức scale phổ biến (DPI / Zoom)
        self.default_scales = default_scales or [1.0, 0.9, 1.1, 0.8, 1.2, 0.75, 1.25]

    async def find_template(
        self,
        screen_image: Image.Image | Path | str,
        template_image: Image.Image | Path | str,
        confidence: float = 0.8,
        scales: list[float] | None = None,
    ) -> tuple[int, int] | None:
        """
        Tìm kiếm ảnh mẫu trên ảnh màn hình.
        Chạy trong ThreadPool để không block async event loop.
        Trả về (center_x, center_y) nếu độ tương đồng >= confidence, ngược lại trả về None.
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self._sync_find_template,
            screen_image,
            template_image,
            confidence,
            scales,
        )

    def _sync_find_template(
        self,
        screen_image: Image.Image | Path | str,
        template_image: Image.Image | Path | str,
        confidence: float = 0.8,
        scales: list[float] | None = None,
    ) -> tuple[int, int] | None:
        screen_mat = self._to_gray_ndarray(screen_image, "screen_image")
        template_mat = self._to_gray_ndarray(template_image, "template_image")

        screen_h, screen_w = screen_mat.shape[:2]
        tpl_orig_h, tpl_orig_w = template_mat.shape[:2]

        if tpl_orig_h > screen_h or tpl_orig_w > screen_w:
            logger.warning(
                f"Kích thước template ({tpl_orig_w}x{tpl_orig_h}) lớn hơn ảnh chụp màn hình ({screen_w}x{screen_h})."
            )
            return None

        # Guard: Nếu template là ảnh đơn sắc hoàn toàn (không có họa tiết/đường nét),
        # thuật toán tương quan chuẩn hóa sẽ bị chia cho 0 và sinh kết quả ảo.
        if float(np.std(template_mat)) < 1e-3:
            logger.warning("Template ảnh không có đặc trưng hoặc là mảng màu đơn sắc hoàn toàn.")
            return None

        test_scales = scales or self.default_scales

        best_max_val = -1.0
        best_loc: tuple[int, int] | None = None
        best_scaled_dims: tuple[int, int] | None = None

        # 1. Thử tỷ lệ 1.0 trước (đường dẫn tối ưu nhanh nhất)
        res = cv2.matchTemplate(screen_mat, template_mat, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= confidence:
            center_x = max_loc[0] + tpl_orig_w // 2
            center_y = max_loc[1] + tpl_orig_h // 2
            logger.debug(
                f"🎯 Khớp template tại tỷ lệ 1.0: max_val={max_val:.3f} >= {confidence}, center=({center_x}, {center_y})"
            )
            return (int(center_x), int(center_y))

        best_max_val = max_val
        best_loc = max_loc
        best_scaled_dims = (tpl_orig_w, tpl_orig_h)

        # 2. Thử các tỷ lệ scale khác nếu tỷ lệ 1.0 chưa đạt confidence
        for scale in test_scales:
            if abs(scale - 1.0) < 1e-4:
                continue

            scaled_w = int(tpl_orig_w * scale)
            scaled_h = int(tpl_orig_h * scale)

            if scaled_w < 5 or scaled_h < 5 or scaled_w > screen_w or scaled_h > screen_h:
                continue

            scaled_tpl = cv2.resize(
                template_mat, (scaled_w, scaled_h), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
            )
            res = cv2.matchTemplate(screen_mat, scaled_tpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)

            if max_val > best_max_val:
                best_max_val = max_val
                best_loc = max_loc
                best_scaled_dims = (scaled_w, scaled_h)

            if max_val >= confidence:
                center_x = max_loc[0] + scaled_w // 2
                center_y = max_loc[1] + scaled_h // 2
                logger.debug(
                    f"🎯 Khớp template tại tỷ lệ {scale:.2f}: max_val={max_val:.3f} >= {confidence}, center=({center_x}, {center_y})"
                )
                return (int(center_x), int(center_y))

        logger.info(
            f"❌ Không tìm thấy template đạt confidence={confidence}. Điểm tương đồng cao nhất ghi nhận: {best_max_val:.3f}"
        )
        return None

    async def find_text(
        self,
        screen_image: Image.Image | Path | str,
        target_text: str,
        exact_match: bool = False,
    ) -> tuple[int, int] | None:
        """
        OpenCVEngine thuần túy xử lý template matching.
        find_text được ủy quyền cho OCREngine.
        """
        return None

    def _to_gray_ndarray(self, image_input: Image.Image | Path | str, arg_name: str) -> np.ndarray:
        """Chuyển đổi input (PIL Image / Path / str) thành ndarray grayscale của OpenCV."""
        if isinstance(image_input, (str, Path)):
            img_path = Path(image_input).resolve()
            if not img_path.exists():
                raise ExecutorLogicError(
                    message=f"File ảnh {arg_name} không tồn tại: '{img_path}'",
                    error_code="VISION_TEMPLATE_NOT_FOUND",
                )
            mat = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
            if mat is None:
                raise ExecutorLogicError(
                    message=f"Không thể đọc file ảnh {arg_name}: '{img_path}'",
                    error_code="VISION_TEMPLATE_NOT_FOUND",
                )
            return mat

        if isinstance(image_input, Image.Image):
            rgb = np.array(image_input.convert("RGB"))
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

        raise TypeError(f"Loại dữ liệu ảnh không được hỗ trợ cho {arg_name}: {type(image_input)}")
