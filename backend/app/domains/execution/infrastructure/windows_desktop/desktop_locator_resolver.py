from dataclasses import dataclass
import logging
import time
from typing import Any, Literal

from PIL import ImageGrab
import pywinauto
from pywinauto import Desktop
from pywinauto.base_wrapper import BaseWrapper

from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppProtocolSelector,
    AppTarget,
    HwndNode,
    HwndProtocolSelector,
    UiaNode,
    UiaProtocolSelector,
)
from backend.app.domains.execution.application.interfaces.base_locator_resolver import (
    BaseLocatorResolver,
)
from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.domain.exceptions import (
    ExecutorLogicError,
)
from backend.app.infrastructure.storage.base_storage import (
    BaseStorageService,
)

logger = logging.getLogger("DesktopLocatorResolver")


@dataclass
class ResolvedDesktopElement:
    """
    Đại diện cho phần tử Desktop đã được phân giải thành công.
    Hỗ trợ cả phần tử điều khiển thông qua pywinauto (UIA/Win32)
    lẫn tọa độ màn hình (X, Y) tìm thấy qua Computer Vision (Template/OCR).
    """

    wrapper: BaseWrapper | Any | None = None
    coords: tuple[int, int] | None = None
    backend: Literal["uia", "win32", "vision", "ocr"] = "uia"
    target_id: str | None = None

    def click(self, button: str = "left", double: bool = False) -> None:
        """Thực hiện click chuột lên phần tử hoặc tọa độ."""
        btn = "left" if button == "double" else button
        if self.wrapper is not None:
            if double:
                self.wrapper.double_click_input(button=btn)
            else:
                self.wrapper.click_input(button=btn)
        elif self.coords is not None:
            import pywinauto.mouse as mouse

            x, y = self.coords
            if double:
                mouse.double_click(button=btn, coords=(x, y))
            else:
                mouse.click(button=btn, coords=(x, y))
        else:
            raise ExecutorLogicError(
                message=f"Không có wrapper hoặc tọa độ để click vào target '{self.target_id}'",
                error_code="ELEMENT_NOT_INTERACTABLE",
            )

    def hover(self) -> None:
        """Rê chuột đến vị trí phần tử."""
        if self.wrapper is not None:
            rect = self.wrapper.rectangle()
            center_x = (rect.left + rect.right) // 2
            center_y = (rect.top + rect.bottom) // 2
            import pywinauto.mouse as mouse

            mouse.move(coords=(center_x, center_y))
        elif self.coords is not None:
            import pywinauto.mouse as mouse

            mouse.move(coords=self.coords)
        else:
            raise ExecutorLogicError(
                message=f"Không có wrapper hoặc tọa độ để hover vào target '{self.target_id}'",
                error_code="ELEMENT_NOT_INTERACTABLE",
            )

    def fill(self, value: str, clear_first: bool = True, typing_delay_ms: int = 0) -> None:
        """Điền văn bản vào phần tử."""
        if self.wrapper is not None:
            if clear_first:
                try:
                    self.wrapper.set_edit_text("")
                except Exception:
                    # Fallback dùng select all + Backspace
                    self.wrapper.click_input()
                    import pywinauto.keyboard as keyboard

                    keyboard.send_keys("^a{BACKSPACE}")

            if typing_delay_ms > 0:
                self.wrapper.type_keys(value, with_spaces=True, pause=typing_delay_ms / 1000.0)
            else:
                try:
                    self.wrapper.set_edit_text(value)
                except Exception:
                    self.wrapper.type_keys(value, with_spaces=True, with_tabs=True)
        elif self.coords is not None:
            self.click(button="left")
            import pywinauto.keyboard as keyboard

            if clear_first:
                keyboard.send_keys("^a{BACKSPACE}")
            if typing_delay_ms > 0:
                for char in value:
                    keyboard.send_keys(char)
                    time.sleep(typing_delay_ms / 1000.0)
            else:
                keyboard.send_keys(value, with_spaces=True)
        else:
            raise ExecutorLogicError(
                message=f"Không có wrapper hoặc tọa độ để điền dữ liệu vào target '{self.target_id}'",
                error_code="ELEMENT_NOT_INTERACTABLE",
            )

    def clear(self) -> None:
        """Xóa trắng nội dung phần tử."""
        self.fill("", clear_first=True)

    def get_text(self) -> str:
        """Trích xuất văn bản từ phần tử."""
        if self.wrapper is not None:
            try:
                # Thử các thuộc tính đọc text phổ biến của UIA và Win32
                for attr in ("window_text", "texts", "legacy_properties"):
                    val = getattr(self.wrapper, attr, None)
                    if callable(val):
                        res = val()
                        if isinstance(res, list) and res:
                            return "\n".join(str(item) for item in res if item)
                        if isinstance(res, str) and res:
                            return res
                if hasattr(self.wrapper, "element_info"):
                    return self.wrapper.element_info.name or ""
            except Exception:
                pass
            return ""
        return ""

    def get_attribute(self, attr_name: str) -> Any:
        """Lấy giá trị thuộc tính cụ thể (name, value, is_checked...)."""
        if self.wrapper is not None:
            if attr_name == "name":
                val = getattr(self.wrapper.element_info, "name", "")
                return val if val else self.get_text()
            if attr_name == "value":
                try:
                    return self.wrapper.get_value()
                except Exception:
                    return self.get_text()
            if attr_name == "is_checked":
                try:
                    return bool(self.wrapper.get_toggle_state() or self.wrapper.is_checked())
                except Exception:
                    return False
            if attr_name == "text":
                return self.get_text()
        return None

    def wait_for(self, state: str = "visible", timeout_s: float = 5.0) -> bool:
        """Chờ phần tử đạt trạng thái mong muốn (exists, visible, enabled, hidden)."""
        if self.wrapper is not None:
            end_time = time.time() + timeout_s
            while time.time() < end_time:
                try:
                    if state == "exists":
                        if self.wrapper.exists():
                            return True
                    elif state == "visible":
                        if self.wrapper.is_visible():
                            return True
                    elif state == "enabled":
                        if self.wrapper.is_enabled():
                            return True
                    elif state == "hidden":
                        if not self.wrapper.is_visible():
                            return True
                except Exception:
                    if state == "hidden":
                        return True
                time.sleep(0.2)
            return False
        elif self.coords is not None:
            return True
        return False


class DesktopLocatorResolver(BaseLocatorResolver[ResolvedDesktopElement]):
    """
    Bộ phân giải locator cho nền tảng Windows Desktop.
    Hỗ trợ:
      1. Cây phả hệ UI Automation (UIA) - pywinauto backend='uia'
      2. Cây phả hệ Win32 HWND - pywinauto backend='win32'
      3. Fallback sang Computer Vision (OpenCV Template / Tesseract OCR)
    """

    def __init__(
        self,
        vision_engine: BaseVisionEngine | None = None,
        storage_service: BaseStorageService | None = None,
    ):
        self._uia_desktop = Desktop(backend="uia")
        self._win32_desktop = Desktop(backend="win32")
        if vision_engine is None:
            try:
                from backend.app.domains.execution.infrastructure.vision_services.composite_vision_engine import (
                    CompositeVisionEngine,
                )
                vision_engine = CompositeVisionEngine()
            except Exception as e:
                logger.warning(f"Không thể khởi tạo CompositeVisionEngine: {e}")
        self.vision_engine = vision_engine
        self.storage_service = storage_service

    def resolve(self, locator_strategy: Any, hwnd: int | None = None) -> ResolvedDesktopElement:
        """
        Phân giải AppTarget hoặc ProtocolSelector thành ResolvedDesktopElement.
        Nếu có hwnd từ Scope, sẽ neo trực tiếp root window vào HWND đó.
        """
        if isinstance(locator_strategy, AppTarget):
            return self._resolve_app_target(locator_strategy, hwnd=hwnd)

        if isinstance(locator_strategy, UiaProtocolSelector):
            return self._resolve_uia_path(locator_strategy.path, hwnd=hwnd)

        if isinstance(locator_strategy, HwndProtocolSelector):
            return self._resolve_hwnd_path(locator_strategy.path, hwnd=hwnd)

        raise ValueError(f"Kiểu locator_strategy không được hỗ trợ: {type(locator_strategy)}")

    def _resolve_app_target(self, target: AppTarget, hwnd: int | None = None) -> ResolvedDesktopElement:
        timeout_s = target.timeout_ms / 1000.0

        for mechanism in target.search_order:
            if mechanism == "protocol" and target.protocol:
                try:
                    if target.protocol.engine == "uia":
                        return self._resolve_uia_path(
                            target.protocol.path, target_id=target.target_id, hwnd=hwnd, timeout_s=timeout_s
                        )
                    elif target.protocol.engine in ("hwnd", "win32"):
                        return self._resolve_hwnd_path(
                            target.protocol.path, target_id=target.target_id, hwnd=hwnd, timeout_s=timeout_s
                        )
                except Exception as e:
                    logger.debug(f"Protocol resolution cho '{target.target_id}' thất bại: {e}")

            elif mechanism == "image" and target.image and self.vision_engine:
                screen = None
                try:
                    # Chụp toàn màn hình để đối sánh template
                    screen = ImageGrab.grab(all_screens=True)
                except Exception:
                    try:
                        screen = ImageGrab.grab()
                    except Exception as grab_err:
                        logger.warning(f"Lỗi chụp màn hình cho template matching: {grab_err}")

                if screen is not None:
                    try:
                        from pathlib import Path

                        # Lazy-load ảnh mẫu từ Storage Service nếu là relative path
                        tpl_path = target.image.template_image_path
                        if self.storage_service and not Path(tpl_path).is_absolute():
                            clean_rel = tpl_path.removeprefix("assets/").removeprefix("assets://")
                            try:
                                resolved_file = self.storage_service.get_file_path(
                                    category="assets", relative_path=clean_rel
                                )
                                tpl_path = str(resolved_file)
                            except Exception as storage_err:
                                logger.debug(
                                    f"Không tìm thấy template '{clean_rel}' trong Storage Assets: {storage_err}"
                                )

                        coords = None
                        from backend.app.domains.execution.infrastructure.vision_services.composite_vision_engine import (
                            CompositeVisionEngine,
                        )

                        if isinstance(self.vision_engine, CompositeVisionEngine):
                            coords = self.vision_engine.opencv_engine._sync_find_template(
                                screen_image=screen,
                                template_image=tpl_path,
                                confidence=target.image.confidence,
                            )
                        else:
                            import asyncio

                            res = self.vision_engine.find_template(
                                screen_image=screen,
                                template_image=tpl_path,
                                confidence=target.image.confidence,
                            )
                            if asyncio.iscoroutine(res):
                                try:
                                    loop = asyncio.get_running_loop()
                                except RuntimeError:
                                    loop = None

                                if loop and loop.is_running():
                                    import concurrent.futures

                                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                                        coords = pool.submit(lambda: asyncio.run(res)).result()
                                else:
                                    coords = asyncio.run(res)
                            else:
                                coords = res

                        if coords:
                            logger.info(f"🎯 Phân giải thành công target '{target.target_id}' bằng Image Matching: {coords}")
                            return ResolvedDesktopElement(
                                coords=coords, backend="vision", target_id=target.target_id
                            )
                        else:
                            logger.warning(
                                f"⚠️ Image Matching không tìm thấy '{target.target_id}' (confidence yêu cầu={target.image.confidence})"
                            )
                    except Exception as e:
                        logger.warning(f"Image resolution cho '{target.target_id}' thất bại: {e}")

            elif mechanism == "ocr" and target.ocr and self.vision_engine:
                try:
                    screen = ImageGrab.grab(all_screens=True)
                    import asyncio

                    exact_match = getattr(target.ocr, "match_mode", "") == "exact"
                    coords = asyncio.run(
                        self.vision_engine.find_text(
                            screen_image=screen,
                            target_text=target.ocr.text,
                            exact_match=exact_match,
                        )
                    )
                    if coords:
                        logger.info(f"🎯 Phân giải thành công target '{target.target_id}' bằng OCR: {coords}")
                        return ResolvedDesktopElement(
                            coords=coords, backend="ocr", target_id=target.target_id
                        )
                except Exception as e:
                    logger.debug(f"OCR resolution cho '{target.target_id}' thất bại: {e}")

        raise ExecutorLogicError(
            message=f"Không tìm thấy phần tử desktop cho target '{target.target_id}' theo các cơ chế: {target.search_order}",
            error_code="ELEMENT_NOT_FOUND",
        )

    def _resolve_uia_path(
        self,
        path: list[UiaNode],
        target_id: str | None = None,
        hwnd: int | None = None,
        timeout_s: float | None = None,
    ) -> ResolvedDesktopElement:
        """Duyệt cây phả hệ UIA từ Node gốc (Window) đến Node con đích."""
        if not path:
            raise ExecutorLogicError("Đường dẫn UIA path rỗng.", error_code="ELEMENT_NOT_FOUND")

        current = None
        if hwnd is not None and hwnd > 0:
            try:
                current = self._uia_desktop.window(handle=hwnd)
            except Exception as e:
                logger.debug(f"Không thể neo UIA window theo handle {hwnd}: {e}")
                current = None

        if current is None:
            for i, node in enumerate(path):
                criteria = self._build_uia_criteria(node)
                if i == 0:
                    current = self._uia_desktop.window(**criteria)
                else:
                    current = current.child_window(**criteria)
        else:
            start_idx = 1 if len(path) > 1 and path[0].control_type == "Window" else 0
            for i in range(start_idx, len(path)):
                criteria = self._build_uia_criteria(path[i])
                current = current.child_window(**criteria)

        end_time = time.time() + (timeout_s if timeout_s and timeout_s > 0 else 5.0)
        while True:
            try:
                wrapper = current.wrapper_object()
                return ResolvedDesktopElement(wrapper=wrapper, backend="uia", target_id=target_id)
            except Exception as e:
                if time.time() >= end_time:
                    raise ExecutorLogicError(
                        message=f"Không tìm thấy control UIA trên màn hình: {e}",
                        error_code="ELEMENT_NOT_FOUND",
                    )
                time.sleep(0.2)

    def _resolve_hwnd_path(
        self,
        path: list[HwndNode],
        target_id: str | None = None,
        hwnd: int | None = None,
        timeout_s: float | None = None,
    ) -> ResolvedDesktopElement:
        """Duyệt cây Win32 HWND từ Window gốc đến Control con."""
        if not path:
            raise ExecutorLogicError("Đường dẫn HWND path rỗng.", error_code="ELEMENT_NOT_FOUND")

        current = None
        if hwnd is not None and hwnd > 0:
            try:
                current = self._win32_desktop.window(handle=hwnd)
            except Exception as e:
                logger.debug(f"Không thể neo Win32 window theo handle {hwnd}: {e}")
                current = None

        if current is None:
            for i, node in enumerate(path):
                criteria = self._build_hwnd_criteria(node)
                if i == 0:
                    current = self._win32_desktop.window(**criteria)
                else:
                    current = current.child_window(**criteria)
        else:
            start_idx = 1 if len(path) > 1 and (path[0].class_name or "").lower() in ("#32770", "window") else 0
            for i in range(start_idx, len(path)):
                criteria = self._build_hwnd_criteria(path[i])
                current = current.child_window(**criteria)

        end_time = time.time() + (timeout_s if timeout_s and timeout_s > 0 else 5.0)
        while True:
            try:
                wrapper = current.wrapper_object()
                return ResolvedDesktopElement(wrapper=wrapper, backend="win32", target_id=target_id)
            except Exception as e:
                if time.time() >= end_time:
                    raise ExecutorLogicError(
                        message=f"Không tìm thấy control Win32 trên màn hình: {e}",
                        error_code="ELEMENT_NOT_FOUND",
                    )
                time.sleep(0.2)

    @staticmethod
    def _build_uia_criteria(node: UiaNode) -> dict[str, Any]:
        criteria: dict[str, Any] = {}
        if node.automation_id:
            criteria["auto_id"] = node.automation_id
        if node.control_type:
            criteria["control_type"] = node.control_type
        if node.class_name:
            criteria["class_name"] = node.class_name
        if node.name:
            criteria["title"] = node.name
        if node.index is not None:
            criteria["found_index"] = node.index
        return criteria

    @staticmethod
    def _build_hwnd_criteria(node: HwndNode) -> dict[str, Any]:
        criteria: dict[str, Any] = {}
        if node.class_name:
            criteria["class_name"] = node.class_name
        if node.title:
            criteria["title"] = node.title
        elif node.name:
            criteria["title"] = node.name
        if node.control_id is not None:
            criteria["control_id"] = node.control_id
        if node.index is not None:
            criteria["found_index"] = node.index
        return criteria
