from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_steps import (
    WaitForTabStep,
)
from backend.app.domains.execution.domain.exceptions import ExecutorLogicError
from backend.app.domains.execution.infrastructure.playwright.playwright_executor import (
    PlaywrightExecutor,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_session import (
    PlaywrightSession,
)


@pytest.fixture
def mock_page_1():
    page = AsyncMock()
    page.url = "https://example.com/home"
    page.title = AsyncMock(return_value="Home Page")
    page.bring_to_front = AsyncMock()
    page.is_closed = MagicMock(return_value=False)
    return page


@pytest.fixture
def mock_page_2():
    page = AsyncMock()
    page.url = "https://example.com/dashboard"
    page.title = AsyncMock(return_value="Dashboard - Overview")
    page.bring_to_front = AsyncMock()
    page.is_closed = MagicMock(return_value=False)
    return page


@pytest.fixture
def mock_context(mock_page_1, mock_page_2):
    context = MagicMock()
    context.pages = [mock_page_1, mock_page_2]
    context.on = MagicMock()
    return context


class TestPlaywrightSession:
    @pytest.mark.asyncio
    async def test_session_init_and_pages(self, mock_page_1, mock_context):
        mock_page_1.context = mock_context
        session = PlaywrightSession(
            active_page=mock_page_1, browser_context=mock_context
        )

        assert session.active_page == mock_page_1
        assert len(session.pages) == 2
        mock_context.on.assert_called_with("page", session._on_new_page)

    @pytest.mark.asyncio
    async def test_session_new_page_event(self, mock_page_1, mock_context):
        session = PlaywrightSession(
            active_page=mock_page_1, browser_context=mock_context
        )
        new_p = AsyncMock()
        new_p.url = "https://example.com/popup"
        new_p.is_closed = MagicMock(return_value=False)

        session._on_new_page(new_p)
        assert new_p in session.pages

    def test_resolve_devtools_active_port_success(self, tmp_path):
        port_file = tmp_path / "DevToolsActivePort"
        port_file.write_text(
            "54321\n/devtools/browser/abc\n", encoding="utf-8"
        )

        resolved_port = PlaywrightSession.resolve_devtools_active_port(
            tmp_path, timeout_seconds=1.0
        )
        assert resolved_port == 54321

    def test_resolve_devtools_active_port_timeout(self, tmp_path):
        with pytest.raises(TimeoutError):
            PlaywrightSession.resolve_devtools_active_port(
                tmp_path, timeout_seconds=0.3
            )

    def test_resolve_devtools_active_port_singleton_lock_raises(self, tmp_path):
        # Tạo file SingletonLock giả lập profile đang bị chiếm giữ
        lock_file = tmp_path / "SingletonLock"
        lock_file.write_text("lock_content", encoding="utf-8")

        with pytest.raises(ExecutorLogicError) as exc_info:
            PlaywrightSession.resolve_devtools_active_port(
                tmp_path, timeout_seconds=1.0
            )

        assert exc_info.value.error_code == "BROWSER_PROFILE_LOCKED"
        assert "SingletonLock" in str(exc_info.value)


class TestPlaywrightContextAwareMultiTab:
    @pytest.mark.asyncio
    async def test_execute_wait_for_tab_with_unbound_filter(
        self, mock_page_1, mock_page_2, mock_context
    ):
        mock_page_1.context = mock_context
        mock_page_2.context = mock_context

        # Khởi tạo executor với mock_page_1 gắn vào scope="browser_main"
        executor = PlaywrightExecutor(
            page=mock_page_1, scope="browser_main"
        )

        # Tab mới mở là mock_page_2
        step = WaitForTabStep(
            type="wait_for_tab",
            step_id="step_wait_new_tab",
            scope="browser_main",
            assign_scope="tab_dashboard",
            url_pattern=r"dashboard",
            timeout_ms=1000,
        )
        exec_dto = ExecutableStepDTO(step=step)

        result = await executor.execute_step(exec_dto)

        assert result.status == "SUCCESS"
        assert executor.registry.has("tab_dashboard") is True
        assert executor.registry.get("tab_dashboard") == mock_page_2
        mock_page_2.bring_to_front.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_connect_cdp_over_devtools_active_port(
        self, mock_page_1, tmp_path
    ):
        port_file = tmp_path / "DevToolsActivePort"
        port_file.write_text("9222\n/devtools/browser/xyz\n", encoding="utf-8")

        mock_attached_page = AsyncMock()
        mock_attached_page.url = "http://attached.example.com"
        mock_attached_context = MagicMock()
        mock_attached_context.pages = [mock_attached_page]
        mock_attached_context.on = MagicMock()

        mock_browser = AsyncMock()
        mock_browser.contexts = [mock_attached_context]

        mock_pw = AsyncMock()
        mock_pw.chromium.connect_over_cdp.return_value = mock_browser

        with patch(
            "playwright.async_api.async_playwright"
        ) as mock_pw_factory:
            mock_cm = AsyncMock()
            mock_cm.start.return_value = mock_pw
            mock_pw_factory.return_value = mock_cm

            executor = PlaywrightExecutor()
            attached_page = await executor.connect_cdp(
                assign_scope="browser_chrome",
                user_data_dir=tmp_path,
            )

            assert attached_page == mock_attached_page
            assert executor.registry.has("browser_chrome") is True
            mock_pw.chromium.connect_over_cdp.assert_awaited_once_with(
                "http://127.0.0.1:9222"
            )
