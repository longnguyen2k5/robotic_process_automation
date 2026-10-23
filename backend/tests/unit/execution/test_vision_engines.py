from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image, ImageDraw
import pytest

from backend.app.domains.execution.domain.exceptions import ExecutorLogicError
from backend.app.domains.execution.infrastructure.vision_services.composite_vision_engine import (
    CompositeVisionEngine,
)
from backend.app.domains.execution.infrastructure.vision_services.ocr_engine import (
    OCREngine,
)
from backend.app.domains.execution.infrastructure.vision_services.opencv_engine import (
    OpenCVEngine,
)


@pytest.fixture
def synthetic_screen_and_template():
    """Tạo ảnh màn hình và ảnh template có họa tiết/đường nét để test template matching."""
    # Screen 400x300 màu nền xám nhạt
    screen = Image.new("RGB", (400, 300), color=(240, 240, 240))

    # Tạo template 60x40 có viền và hình khối bên trong (giống UI button)
    template = Image.new("RGB", (60, 40), color=(50, 100, 200))
    tpl_draw = ImageDraw.Draw(template)
    tpl_draw.rectangle([5, 5, 55, 35], outline=(255, 255, 0), width=2)
    tpl_draw.ellipse([20, 10, 40, 30], fill=(255, 255, 255))

    # Paste template lên screen tại tọa độ x=100, y=80
    screen.paste(template, (100, 80))
    # Tâm dự kiến: x = 100 + 30 = 130, y = 80 + 20 = 100
    return screen, template, (130, 100)


class TestOpenCVEngine:
    @pytest.mark.asyncio
    async def test_find_template_exact_match(self, synthetic_screen_and_template):
        screen, template, expected_center = synthetic_screen_and_template
        engine = OpenCVEngine()

        result = await engine.find_template(screen, template, confidence=0.85)

        assert result is not None
        center_x, center_y = result
        assert abs(center_x - expected_center[0]) <= 2
        assert abs(center_y - expected_center[1]) <= 2

    @pytest.mark.asyncio
    async def test_find_template_not_found(self):
        screen = Image.new("RGB", (200, 200), color=(240, 240, 240))
        # Template có họa tiết ngôi sao nhưng không có trên màn hình
        template = Image.new("RGB", (40, 40), color=(20, 30, 80))
        draw = ImageDraw.Draw(template)
        draw.line([0, 0, 40, 40], fill=(255, 255, 255), width=3)
        draw.line([0, 40, 40, 0], fill=(255, 255, 255), width=3)

        engine = OpenCVEngine()

        result = await engine.find_template(screen, template, confidence=0.8)
        assert result is None

    @pytest.mark.asyncio
    async def test_find_template_file_path(self, synthetic_screen_and_template, tmp_path):
        screen, template, expected_center = synthetic_screen_and_template
        screen_file = tmp_path / "screen.png"
        tpl_file = tmp_path / "tpl.png"
        screen.save(screen_file)
        template.save(tpl_file)

        engine = OpenCVEngine()
        result = await engine.find_template(screen_file, tpl_file, confidence=0.8)

        assert result is not None
        assert abs(result[0] - expected_center[0]) <= 2
        assert abs(result[1] - expected_center[1]) <= 2

    @pytest.mark.asyncio
    async def test_find_template_nonexistent_file_raises_error(self, tmp_path):
        engine = OpenCVEngine()
        fake_path = tmp_path / "does_not_exist.png"

        with pytest.raises(ExecutorLogicError) as exc_info:
            await engine.find_template(fake_path, fake_path)
        assert exc_info.value.error_code == "VISION_TEMPLATE_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_find_template_larger_than_screen(self):
        screen = Image.new("RGB", (50, 50), color=(255, 255, 255))
        template = Image.new("RGB", (100, 100), color=(0, 0, 0))
        engine = OpenCVEngine()

        result = await engine.find_template(screen, template)
        assert result is None

    @pytest.mark.asyncio
    async def test_find_text_returns_none(self):
        screen = Image.new("RGB", (100, 100), color=(255, 255, 255))
        engine = OpenCVEngine()
        result = await engine.find_text(screen, "Hello")
        assert result is None


class TestOCREngine:
    @pytest.fixture
    def mock_paddle_results(self):
        """Mock output từ PaddleOCR ocr()."""
        return [
            [
                # "Welcome" từ (50, 40) đến (110, 60) -> tâm (80, 50)
                [
                    [[50.0, 40.0], [110.0, 40.0], [110.0, 60.0], [50.0, 60.0]],
                    ("Welcome", 0.98),
                ],
                # "to"
                [
                    [[120.0, 40.0], [140.0, 40.0], [140.0, 60.0], [120.0, 60.0]],
                    ("to", 0.95),
                ],
                # "RPA" từ (150, 40) đến (190, 60)
                [
                    [[150.0, 40.0], [190.0, 40.0], [190.0, 60.0], [150.0, 60.0]],
                    ("RPA", 0.99),
                ],
                # "System" từ (200, 40) đến (250, 60)
                [
                    [[200.0, 40.0], [250.0, 40.0], [250.0, 60.0], [200.0, 60.0]],
                    ("System", 0.97),
                ],
            ]
        ]

    @pytest.mark.asyncio
    async def test_find_single_word(self, mock_paddle_results):
        mock_client = MagicMock()
        mock_client.ocr.return_value = mock_paddle_results
        engine = OCREngine(ocr_client=mock_client)

        img = Image.new("RGB", (300, 100), color=(255, 255, 255))
        coords = await engine.find_text(img, "welcome", exact_match=False)

        assert coords == (80, 50)

    @pytest.mark.asyncio
    async def test_find_multi_word_phrase(self, mock_paddle_results):
        mock_client = MagicMock()
        mock_client.ocr.return_value = mock_paddle_results
        engine = OCREngine(ocr_client=mock_client)

        img = Image.new("RGB", (300, 100), color=(255, 255, 255))
        coords = await engine.find_text(img, "RPA System", exact_match=True)

        # Cụm "RPA System" có xs=[150..250], ys=[40..60] -> tâm (200, 50)
        assert coords == (200, 50)

    @pytest.mark.asyncio
    async def test_find_text_not_found(self, mock_paddle_results):
        mock_client = MagicMock()
        mock_client.ocr.return_value = mock_paddle_results
        engine = OCREngine(ocr_client=mock_client)

        img = Image.new("RGB", (300, 100), color=(255, 255, 255))
        coords = await engine.find_text(img, "Checkout")
        assert coords is None

    @pytest.mark.asyncio
    async def test_find_text_empty_query(self):
        engine = OCREngine()
        img = Image.new("RGB", (100, 100))
        assert await engine.find_text(img, "") is None
        assert await engine.find_text(img, "   ") is None

    @pytest.mark.asyncio
    async def test_find_text_paddle_error_handled(self):
        mock_client = MagicMock()
        mock_client.ocr.side_effect = RuntimeError("Paddle runtime exception")
        engine = OCREngine(ocr_client=mock_client)

        img = Image.new("RGB", (100, 100))
        result = await engine.find_text(img, "Login")
        assert result is None

    @pytest.mark.asyncio
    async def test_find_template_returns_none(self):
        engine = OCREngine()
        img = Image.new("RGB", (100, 100))
        result = await engine.find_template(img, img)
        assert result is None


class TestCompositeVisionEngine:
    @pytest.mark.asyncio
    async def test_composite_delegates_template_and_text(self):
        mock_opencv = MagicMock()
        mock_opencv.find_template = MagicMock(return_value=(120, 240))
        mock_ocr = MagicMock()
        mock_ocr.find_text = MagicMock(return_value=(300, 450))

        # Biến thành async mock
        import asyncio

        async def async_tpl(*args, **kwargs):
            return (120, 240)

        async def async_text(*args, **kwargs):
            return (300, 450)

        mock_opencv.find_template.side_effect = async_tpl
        mock_ocr.find_text.side_effect = async_text

        composite = CompositeVisionEngine(
            opencv_engine=mock_opencv,
            ocr_engine=mock_ocr,
        )

        img = Image.new("RGB", (100, 100))
        tpl_result = await composite.find_template(img, img)
        text_result = await composite.find_text(img, "Button")

        assert tpl_result == (120, 240)
        assert text_result == (300, 450)
