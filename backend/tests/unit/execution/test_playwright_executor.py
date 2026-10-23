from unittest.mock import AsyncMock, MagicMock
from pathlib import Path
import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.locator import (
    ElementNode,
    LocatorStrategy,
    PhysicalTraits,
    TextTraits,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    AttachWebStep,
    ClickStep,
    ClipboardStep,
    DialogStep,
    ExtractListStep,
    ExtractStateStep,
    ExtractStateTarget,
    ExtractStep,
    ExtractTarget,
    FillStep,
    GobackStep,
    GotoStep,
    HoverStep,
    InterceptorStep,
    KeyPressStep,
    SelectStep,
    SleepStep,
    WaitForElementStep,
    WaitForUrlStep,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import WebTarget
from backend.app.domains.execution.domain.exceptions import (
    ExecutorLogicError,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_executor import (
    PlaywrightExecutor,
)


@pytest.fixture
def mock_locator():
    loc = MagicMock()
    loc.click = AsyncMock()
    loc.hover = AsyncMock()
    loc.fill = AsyncMock()
    loc.clear = AsyncMock()
    loc.press_sequentially = AsyncMock()
    loc.select_option = AsyncMock()
    loc.press = AsyncMock()
    loc.wait_for = AsyncMock()
    loc.inner_text = AsyncMock(return_value="Total: $24.50")
    loc.get_attribute = AsyncMock(return_value="Large")
    loc.count = AsyncMock(return_value=1)
    loc.all_inner_texts = AsyncMock(return_value=["Bacon", "Mushroom"])
    loc.evaluate_all = AsyncMock(return_value=["opt1", "opt2"])
    loc.evaluate = AsyncMock()
    return loc


@pytest.fixture
def mock_page(mock_locator):
    page = MagicMock()
    page.goto = AsyncMock()
    page.wait_for_timeout = AsyncMock()
    page.go_back = AsyncMock()
    page.wait_for_url = AsyncMock()
    page.screenshot = AsyncMock()
    page.bring_to_front = AsyncMock()
    page.evaluate = AsyncMock()
    page.once = MagicMock()
    page.add_locator_handler = AsyncMock()
    page.url = "https://pizza.example.com/order"

    page.locator = MagicMock(return_value=mock_locator)
    page.frame_locator = MagicMock(return_value=mock_locator)

    # Keyboard mock
    page.keyboard = MagicMock()
    page.keyboard.press = AsyncMock()

    # Context cookies mock
    page.context = MagicMock()
    page.context.cookies = AsyncMock(
        return_value=[
            {"name": "session_id", "value": "xyz123"},
            {"name": "auth_token", "value": "secret_tok"},
        ]
    )

    return page


@pytest.fixture
def mock_storage():
    storage = MagicMock()
    storage.upload_file = AsyncMock(
        side_effect=lambda category, relative_path, content_or_file: (
            f"http://storage.example.com/{category}/{relative_path}"
        )
    )
    return storage


@pytest.fixture
def executor(mock_page, mock_storage):
    return PlaywrightExecutor(page=mock_page, scope="web_main", storage_service=mock_storage)


@pytest.fixture
def sample_locator_strategy():
    return LocatorStrategy(
        target=ElementNode(
            physical=PhysicalTraits(
                tag_name="button",
                stable_attributes={"class": "btn-submit-action"},
            ),
            text=TextTraits(exact_match="Submit order"),
        )
    )


@pytest.fixture
def sample_target(sample_locator_strategy):
    return WebTarget(dom=sample_locator_strategy)


class TestPlaywrightExecutor:
    # -------------------------------------------------------------
    # 1. TEST EXECUTE_STEP TỔNG QUÁT & ERROR MAPPING
    # -------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_execute_step_success(self, executor, mock_page):
        step = GotoStep(
            type="goto",
            step_id="step_goto_home",
            scope="web_main",
            target_url="https://pizza.example.com",
            timeout_ms=5000,
        )
        dto = ExecutableStepDTO(step=step)

        result = await executor.execute_step(dto)

        assert result.status == "SUCCESS"
        assert result.duration_ms >= 0
        assert result.extracted_data is None
        mock_page.goto.assert_awaited_once_with(
            url="https://pizza.example.com", timeout=5000, wait_until="domcontentloaded"
        )
        mock_page.bring_to_front.assert_awaited()

    @pytest.mark.asyncio
    async def test_execute_step_failure_playwright_timeout(
        self, executor, mock_page, sample_target
    ):
        mock_page.locator.return_value.click.side_effect = PlaywrightTimeoutError(
            "Element not visible within 5000ms"
        )

        step = ClickStep(
            type="click",
            step_id="step_click_missing_btn",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            timeout_ms=5000,
            force_interaction=False,
        )
        dto = ExecutableStepDTO(step=step, resolved_target=sample_target)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "PW_TIMEOUT"
        assert "Element not visible" in result.error_message

    @pytest.mark.asyncio
    async def test_execute_step_failure_custom_logic_error(
        self, executor, mock_page, sample_target
    ):
        step = ExtractStep(
            type="extract",
            step_id="step_extract_missing_attr",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(target_type="attribute", attribute_name=None),
        )
        dto = ExecutableStepDTO(step=step, resolved_target=sample_target)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "EXTRACT_FAILED"

    @pytest.mark.asyncio
    async def test_execute_step_unsupported_type_raises(self, executor):
        mock_unsupported_step = MagicMock()
        mock_unsupported_step.type = "unsupported_unknown_step"
        mock_unsupported_step.step_id = "step_unknown"
        mock_unsupported_step.scope = "web_main"
        dto = ExecutableStepDTO(step=mock_unsupported_step)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "UNKNOWN_ERROR"

    @pytest.mark.asyncio
    async def test_execute_step_scope_not_found(self, executor, sample_target):
        step = ClickStep(
            type="click",
            step_id="step_click_unknown_scope",
            scope="unregistered_tab",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
        )
        dto = ExecutableStepDTO(step=step, resolved_target=sample_target)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "SCOPE_NOT_FOUND"

    # -------------------------------------------------------------
    # 2. TEST CAPTURE_SCREENSHOT
    # -------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_capture_screenshot_success(self, executor, mock_page, tmp_path):
        saved_path = await executor.capture_screenshot(
            workflow_id="wf-test-01",
            run_id="run-test-01",
            action_id="actions/test_action",
            step_id="step_submit_failed",
            audit_dir=str(tmp_path),
            tag="failed",
        )
        assert saved_path is not None
        assert "step_submit_failed_failed.png" in saved_path
        mock_page.screenshot.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_capture_screenshot_handles_exception(
        self, executor, mock_page, tmp_path
    ):
        mock_page.screenshot.side_effect = Exception("Screenshot device error")
        saved_path = await executor.capture_screenshot(
            workflow_id="wf-test-01",
            run_id="run-test-01",
            action_id="actions/test_action",
            step_id="step_fail",
            audit_dir=str(tmp_path),
        )
        assert saved_path is None

    # -------------------------------------------------------------
    # 3. TEST TỪNG HANDLER BẤT ĐỒNG BỘ CỤ THỂ
    # -------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_handle_sleep(self, executor, mock_page):
        step = SleepStep(type="sleep", step_id="s_sleep", scope="web_main", timeout_ms=3000)
        await executor._handle_sleep(step)
        mock_page.wait_for_timeout.assert_awaited_once_with(3000)

    @pytest.mark.asyncio
    async def test_handle_goback(self, executor, mock_page):
        step = GobackStep(type="goback", step_id="s_back", scope="web_main", num_steps=2)
        await executor._handle_goback(step)
        assert mock_page.go_back.await_count == 2

    @pytest.mark.asyncio
    async def test_handle_click(self, executor, mock_locator, sample_target):
        step = ClickStep(
            type="click",
            step_id="s_click",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            force_interaction=True,
            timeout_ms=8000,
        )
        await executor._handle_click(step, target=sample_target)
        mock_locator.click.assert_awaited_once_with(force=True, timeout=8000)

    @pytest.mark.asyncio
    async def test_handle_hover(self, executor, mock_locator, sample_target):
        step = HoverStep(
            type="hover",
            step_id="s_hover",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            force_interaction=False,
            timeout_ms=4000,
        )
        await executor._handle_hover(step, target=sample_target)
        mock_locator.hover.assert_awaited_once_with(force=False, timeout=4000)

    @pytest.mark.asyncio
    async def test_handle_fill_fast_and_sequential(
        self, executor, mock_locator, sample_target
    ):
        step_fast = FillStep(
            type="fill",
            step_id="s_fill_fast",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            input_value="John Doe",
            typing_delay_ms=0,
            force_interaction=False,
            timeout_ms=5000,
        )
        await executor._handle_fill(step_fast, target=sample_target)
        mock_locator.fill.assert_awaited_once_with(
            "John Doe", force=False, timeout=5000
        )

        mock_locator.fill.reset_mock()
        step_seq = FillStep(
            type="fill",
            step_id="s_fill_seq",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            input_value="0901234567",
            typing_delay_ms=50,
            force_interaction=True,
            timeout_ms=6000,
        )
        await executor._handle_fill(step_seq, target=sample_target)
        mock_locator.clear.assert_awaited_once_with(timeout=6000)
        mock_locator.press_sequentially.assert_awaited_once_with(
            "0901234567", delay=50, force=True, timeout=6000
        )

    @pytest.mark.asyncio
    async def test_handle_select(self, executor, mock_locator, sample_target):
        step = SelectStep(
            type="select",
            step_id="s_select",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            option_value="Medium",
            force_interaction=True,
            timeout_ms=7000,
        )
        await executor._handle_select(step, target=sample_target)
        mock_locator.select_option.assert_awaited_once_with(
            "Medium", force=True, timeout=7000
        )

    @pytest.mark.asyncio
    async def test_handle_keypress_on_locator_and_page(
        self, executor, mock_page, mock_locator, sample_target
    ):
        step_loc = KeyPressStep(
            type="keypress",
            step_id="s_key_loc",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            keys=["Control+A", "Backspace"],
            delay_between_keys_ms=10,
            force_interaction=True,
            timeout_ms=3000,
        )
        await executor._handle_keypress(step_loc, target=sample_target)
        assert mock_locator.press.await_count == 2
        assert mock_locator.press.await_count == 2

        step_page = KeyPressStep(
            type="keypress",
            step_id="s_key_page",
            scope="web_main",
            target=None,
            keys=["Enter"],
            delay_between_keys_ms=10,
        )
        await executor._handle_keypress(step_page)
        mock_page.keyboard.press.assert_awaited_once_with("Enter")

    @pytest.mark.asyncio
    async def test_handle_wait_for_element_and_url(
        self, executor, mock_page, mock_locator, sample_target
    ):
        step_el = WaitForElementStep(
            type="wait_for_element",
            step_id="s_wait_el",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            state="visible",
            timeout_ms=9000,
        )
        await executor._handle_wait_for_element(step_el, target=sample_target)
        mock_locator.wait_for.assert_awaited_once_with(state="visible", timeout=9000)

        step_url = WaitForUrlStep(
            type="wait_for_url",
            step_id="s_wait_url",
            scope="web_main",
            url_pattern="**/success",
            timeout_ms=8000,
        )
        await executor._handle_wait_for_url(step_url)
        mock_page.wait_for_url.assert_awaited_once_with("**/success", timeout=8000)

    @pytest.mark.asyncio
    async def test_handle_extract_text_and_attribute(
        self, executor, mock_locator, sample_target
    ):
        step_txt = ExtractStep(
            type="extract",
            step_id="s_ext_txt",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(target_type="text"),
        )
        txt = await executor._handle_extract(step_txt, target=sample_target)
        assert txt == "Total: $24.50"
        mock_locator.inner_text.assert_awaited_once()

        step_attr = ExtractStep(
            type="extract",
            step_id="s_ext_attr",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(
                target_type="attribute", attribute_name="data-val"
            ),
        )
        attr = await executor._handle_extract(step_attr, target=sample_target)
        assert attr == "Large"
        mock_locator.get_attribute.assert_awaited_once_with("data-val", timeout=5000)

    @pytest.mark.asyncio
    async def test_handle_extract_list(
        self, executor, mock_locator, sample_target
    ):
        mock_locator.count.return_value = 0
        step_empty = ExtractListStep(
            type="extract_list",
            step_id="s_ext_empty",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(target_type="text"),
            allow_empty=True,
        )
        res_empty = await executor._handle_extract_list(step_empty, target=sample_target)
        assert res_empty == []

        step_empty_fail = ExtractListStep(
            type="extract_list",
            step_id="s_ext_empty_fail",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(target_type="text"),
            allow_empty=False,
        )
        with pytest.raises(ExecutorLogicError) as exc:
            await executor._handle_extract_list(step_empty_fail, target=sample_target)
        assert exc.value.error_code == "EXTRACT_FAILED"

        mock_locator.count.return_value = 2
        step_success = ExtractListStep(
            type="extract_list",
            step_id="s_ext_ok",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            extract_target=ExtractTarget(target_type="text"),
        )
        res_list = await executor._handle_extract_list(step_success, target=sample_target)
        assert res_list == ["Bacon", "Mushroom"]

    @pytest.mark.asyncio
    async def test_handle_extract_state(self, executor, mock_page):
        mock_page.evaluate.side_effect = lambda script: (
            "jwt_token_123"
            if "localStorage" in script
            else ("session_val" if "sessionStorage" in script else "Luigi's Title")
        )

        step = ExtractStateStep(
            type="extract_state",
            step_id="s_state",
            scope="web_main",
            extract_targets=[
                ExtractStateTarget(state_type="url", alias="order_url"),
                ExtractStateTarget(
                    state_type="cookie", key_name="session_id", alias="session"
                ),
                ExtractStateTarget(
                    state_type="local_storage", key_name="jwt", alias="token"
                ),
                ExtractStateTarget(
                    state_type="session_storage", key_name="sess", alias="sess_data"
                ),
                ExtractStateTarget(
                    state_type="javascript",
                    key_name="document.title",
                    alias="page_title",
                ),
            ],
        )

        data = await executor._handle_extract_state(step)

        assert data["order_url"] == "https://pizza.example.com/order"
        assert data["session"] == "xyz123"
        assert data["token"] == "jwt_token_123"
        assert data["sess_data"] == "session_val"
        assert data["page_title"] == "Luigi's Title"

    @pytest.mark.asyncio
    async def test_handle_clipboard(self, executor, mock_page):
        step_write = ClipboardStep(
            type="clipboard", step_id="s_clip_w", scope="web_main", mode="write", text_value="PROMO100"
        )
        await executor._handle_clipboard(step_write)
        mock_page.evaluate.assert_awaited()

        step_write_missing = ClipboardStep(
            type="clipboard", step_id="s_clip_missing", scope="web_main", mode="write", text_value=None
        )
        with pytest.raises(ExecutorLogicError) as exc1:
            await executor._handle_clipboard(step_write_missing)
        assert exc1.value.error_code == "MISSING_INPUT"

        mock_page.evaluate.return_value = "COPIED_CODE"
        step_read = ClipboardStep(type="clipboard", step_id="s_clip_r", scope="web_main", mode="read")
        res_read = await executor._handle_clipboard(step_read)
        assert res_read == "COPIED_CODE"

        mock_page.evaluate.side_effect = Exception("Permission denied")
        with pytest.raises(ExecutorLogicError) as exc2:
            await executor._handle_clipboard(step_read)
        assert exc2.value.error_code == "CLIPBOARD_DENIED"

    @pytest.mark.asyncio
    async def test_handle_dialog_accept_and_mismatch(self, executor, mock_page):
        step_accept = DialogStep(
            type="dialog",
            step_id="s_dialog_accept",
            scope="web_main",
            expected_text="Confirm Order",
            response="accept",
            prompt_text="YES",
        )
        await executor._handle_dialog(step_accept)
        mock_page.once.assert_called_once()

        _, registered_handler = mock_page.once.call_args[0]

        mock_dialog_match = MagicMock()
        mock_dialog_match.message = "Please Confirm Order to proceed"
        mock_dialog_match.type = "prompt"
        mock_dialog_match.accept = AsyncMock()
        mock_dialog_match.dismiss = AsyncMock()

        await registered_handler(mock_dialog_match)
        mock_dialog_match.accept.assert_awaited_once_with("YES")

        step_fail_mismatch = DialogStep(
            type="dialog",
            step_id="s_dialog_fail",
            scope="web_main",
            expected_text="Warning Popup",
            on_mismatch="dismiss_and_fail",
        )
        await executor._handle_dialog(step_fail_mismatch)
        _, registered_fail_handler = mock_page.once.call_args[0]

        mock_dialog_mismatch = MagicMock()
        mock_dialog_mismatch.message = "Unexpected Advertisement Message"
        mock_dialog_mismatch.dismiss = AsyncMock()

        with pytest.raises(ExecutorLogicError) as exc:
            await registered_fail_handler(mock_dialog_mismatch)
        assert exc.value.error_code == "DIALOG_MISMATCH"
        mock_dialog_mismatch.dismiss.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_handle_interceptor(
        self, executor, mock_page, mock_locator, sample_target
    ):
        step_intercept = InterceptorStep(
            type="interceptor",
            step_id="s_intercept",
            scope="web_main",
            target="domains/pizza/inventory/targets/SAMPLE_TARGET",
            behavior="click",
            times=2,
        )
        await executor._handle_interceptor(step_intercept, target=sample_target)
        mock_page.add_locator_handler.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_cleanup_session_closes_browsers_and_clears_registry(
        self, executor, mock_page
    ):
        mock_browser_1 = AsyncMock()
        mock_browser_2 = AsyncMock()
        executor._connected_browsers = [mock_browser_1, mock_browser_2]

        await executor.cleanup_session()

        mock_browser_1.close.assert_awaited_once()
        mock_browser_2.close.assert_awaited_once()
        assert executor._connected_browsers == []
        assert executor.registry.all_assigned_scopes() == []
        assert executor.current_page is None

    @pytest.mark.asyncio
    async def test_execute_attach_web_step(self, executor, mock_page):
        executor.connect_cdp = AsyncMock(return_value=mock_page)

        step = AttachWebStep(
            type="attach_web",
            step_id="step_attach_chrome",
            assign_scope="pizza_web",
            port=9222,
        )
        dto = ExecutableStepDTO(step=step)
        res = await executor.execute_step(dto)

        assert res.status == "SUCCESS"
        assert res.extracted_data is None
        executor.connect_cdp.assert_awaited_once_with(
            assign_scope="pizza_web",
            cdp_url=None,
            port=9222,
            user_data_dir=None,
            timeout_ms=5000,
        )
