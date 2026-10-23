import logging
import re
import time
from pathlib import Path
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page

from backend.app.domains.execution.domain.exceptions import ExecutorLogicError

logger = logging.getLogger("PlaywrightSession")


class PlaywrightSession:
    """
    Quản lý phiên làm việc đa trang/đa tab (Multi-tab session) của Playwright.
    Theo dõi sự kiện mở tab mới (context.on("page")) và hỗ trợ chuyển đổi tab linh hoạt.
    """

    def __init__(
        self,
        active_page: Page,
        browser_context: BrowserContext | None = None,
        browser: Browser | None = None,
    ):
        self.active_page = active_page
        self.context = browser_context or getattr(active_page, "context", None)
        self.browser = browser
        self._pages: list[Page] = [active_page]

        if self.context and hasattr(self.context, "on") and callable(self.context.on):
            try:
                import inspect
                ret = self.context.on("page", self._on_new_page)
                if inspect.iscoroutine(ret):
                    ret.close()
                if hasattr(self.context, "pages") and self.context.pages:
                    for p in self.context.pages:
                        if p not in self._pages:
                            self._pages.append(p)
            except Exception as e:
                logger.debug(f"Không thể đăng ký listener context.on('page'): {e}")

    def _on_new_page(self, new_page: Page) -> None:
        logger.info(f"📑 Phát hiện tab/trang mới được mở: {new_page}")
        if new_page not in self._pages:
            self._pages.append(new_page)

    @property
    def pages(self) -> list[Page]:
        if self.context and hasattr(self.context, "pages"):
            try:
                for p in self.context.pages:
                    if p not in self._pages:
                        self._pages.append(p)
                self._pages = [
                    p
                    for p in self._pages
                    if not (hasattr(p, "is_closed") and p.is_closed())
                ]
            except Exception:
                pass
        return self._pages

    async def switch_tab(
        self,
        url_pattern: str | None = None,
        title_pattern: str | None = None,
        tab_index: int | None = None,
    ) -> Page:
        current_pages = self.pages

        if not current_pages:
            raise RuntimeError(
                "❌ Không có trang nào khả dụng trong BrowserContext hiện tại."
            )

        target_page: Page | None = None

        if tab_index is not None:
            if 0 <= tab_index < len(current_pages):
                target_page = current_pages[tab_index]
            else:
                raise IndexError(
                    f"❌ Chỉ số tab {tab_index} vượt quá số lượng tab hiện tại ({len(current_pages)} tabs)."
                )

        if target_page is None and url_pattern is not None:
            regex = re.compile(url_pattern)
            for page in current_pages:
                page_url = getattr(page, "url", "")
                if regex.search(page_url) or url_pattern in page_url:
                    target_page = page
                    break

        if target_page is None and title_pattern is not None:
            regex = re.compile(title_pattern)
            for page in current_pages:
                try:
                    page_title = await page.title()
                except Exception:
                    page_title = ""
                if regex.search(page_title) or title_pattern in page_title:
                    target_page = page
                    break

        if target_page is None:
            raise LookupError(
                f"❌ Không tìm thấy tab nào thỏa mãn điều kiện: url='{url_pattern}', title='{title_pattern}', index={tab_index}"
            )

        if hasattr(target_page, "bring_to_front"):
            await target_page.bring_to_front()

        self.active_page = target_page
        return target_page

    @staticmethod
    def resolve_devtools_active_port(
        user_data_dir: str | Path, timeout_seconds: float = 10.0
    ) -> int:
        """
        Đọc cổng gỡ lỗi thực tế từ file DevToolsActivePort do Chromium ghi ra khi khởi chạy với remote-debugging-port=0.
        Kiểm tra fail-fast nếu profile đang bị chiếm bởi một cửa sổ Chrome khác (SingletonLock).
        """
        profile_path = Path(user_data_dir)
        lock_file = profile_path / "SingletonLock"
        if lock_file.exists():
            raise ExecutorLogicError(
                message=(
                    f"Thư mục profile '{user_data_dir}' đang được sử dụng bởi một cửa sổ Chrome khác (SingletonLock). "
                    f"Vui lòng đóng cửa sổ đó trước khi chạy automation."
                ),
                error_code="BROWSER_PROFILE_LOCKED",
            )

        port_file = profile_path / "DevToolsActivePort"
        start_time = time.time()
        while time.time() - start_time < timeout_seconds:
            if port_file.exists():
                try:
                    with open(port_file, "r", encoding="utf-8") as f:
                        lines = [line.strip() for line in f if line.strip()]
                        if lines and lines[0].isdigit():
                            return int(lines[0])
                except Exception:
                    pass
            time.sleep(0.2)

        raise TimeoutError(
            f"Không tìm thấy hoặc không đọc được cổng từ DevToolsActivePort tại '{port_file}' sau {timeout_seconds}s."
        )
