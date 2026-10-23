import asyncio
import logging
from pathlib import Path
import re
import time
from typing import Any

from playwright.async_api import Locator, Page

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    ClickStep,
    ClipboardStep,
    DialogStep,
    ExtractListStep,
    ExtractStateStep,
    ExtractStep,
    FillStep,
    GobackStep,
    GotoStep,
    HoverStep,
    InterceptorStep,
    KeyPressStep,
    SelectStep,
    SleepStep,
    WaitForElementStep,
    WaitForTabStep,
    WaitForUrlStep,
)
from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)
from backend.app.domains.execution.application.interfaces.base_executor import (
    BaseExecutor,
)
from backend.app.domains.execution.application.interfaces.base_locator_resolver import (
    BaseLocatorResolver,
)
from backend.app.domains.execution.domain.bijective_registry import (
    BijectiveRegistry,
)
from backend.app.domains.execution.domain.exceptions import (
    ErrorMapper,
    ExecutorLogicError,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_locator_resolver import (
    PlaywrightLocatorResolver,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_session import (
    PlaywrightSession,
)
from backend.app.infrastructure.storage.base_storage import (
    BaseStorageService,
)

logger = logging.getLogger("PlaywrightExecutor")


class PlaywrightExecutor(BaseExecutor[Locator]):
    """
    Worker thực thi vật lý cho nền tảng Web Playwright theo kiến trúc Context-Aware Multi-Tab.

    Nguyên tắc hoạt động:
    1. Quản lý ánh xạ Scope Alias ↔ Page thông qua BijectiveRegistry.
    2. Con trỏ ngữ cảnh `self.current_page`: Trước mỗi action, tự động trỏ tới Page theo `step.scope` và bring_to_front().
    3. Toàn bộ logic tương tác UI giữ nguyên vẹn trên con trỏ `self.current_page`.
    """

    def __init__(
        self,
        page: Page | None = None,
        scope: str | None = None,
        storage_service: BaseStorageService | None = None,
        session: PlaywrightSession | None = None,
    ):
        self.storage_service = storage_service
        self.session = session
        self.registry: BijectiveRegistry[Page] = BijectiveRegistry(
            name="PlaywrightRegistry"
        )
        self.current_page: Page | None = page
        if page and scope:
            self.registry.register(scope, page, entity_id=page)

        self.resolver: BaseLocatorResolver[Locator] = (
            PlaywrightLocatorResolver(page) if page else None  # type: ignore
        )
        self._playwright_context_manager = None
        self._connected_browsers: list[Any] = []

    @property
    def page(self) -> Page | None:
        """Alias tương thích ngược trỏ tới current_page."""
        return self.current_page

    @page.setter
    def page(self, val: Page) -> None:
        self.current_page = val
        if val:
            self.resolver = PlaywrightLocatorResolver(val)

    async def execute_step(
        self, executable_step: ExecutableStepDTO
    ) -> ExecutorResultDTO:
        start_time = time.time()
        try:
            # 1. Chuyển con trỏ ngữ cảnh sang Page tương ứng của step.scope
            await self._activate_scope_context(executable_step)

            # 2. Định tuyến thực thi trên con trỏ hiện tại
            extracted_data = await self._route_step(executable_step)
            execution_time_ms = int((time.time() - start_time) * 1000)
            return ExecutorResultDTO(
                status="SUCCESS",
                duration_ms=execution_time_ms,
                extracted_data=extracted_data,
            )
        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            error_code = ErrorMapper.get_error_code(e)
            return ExecutorResultDTO(
                status="FAILED",
                duration_ms=execution_time_ms,
                error_code=error_code,
                error_message=str(e),
            )

    async def _activate_scope_context(self, executable_step: ExecutableStepDTO) -> None:
        """
        Cập nhật con trỏ self.current_page theo step.scope trước khi thực thi.
        Nếu là step tạo tab mới (wait_for_tab) thì xử lý riêng trong handler.
        """
        step_obj = executable_step.step if hasattr(executable_step, "step") else executable_step
        if getattr(step_obj, "type", "") in ("wait_for_tab", "attach_web"):
            return

        scope = getattr(executable_step, "scope", None) or getattr(step_obj, "scope", None)
        if scope:
            target_page = self.registry.get(scope)
            self.current_page = target_page
            self.resolver = PlaywrightLocatorResolver(target_page)
            if hasattr(target_page, "bring_to_front"):
                await target_page.bring_to_front()
        elif not self.current_page:
            # Nếu step không có scope và chưa có con trỏ nào được khởi tạo
            step_type = getattr(step_obj, "type", "")
            if step_type not in ("sleep", "clipboard"):
                raise ExecutorLogicError(
                    message=f"Step '{getattr(step_obj, 'step_id', '')}' thiếu thuộc tính 'scope' bắt buộc.",
                    error_code="SCOPE_NOT_FOUND",
                )

    async def capture_screenshot(
        self,
        workflow_id: str,
        run_id: str,
        action_id: str,
        step_id: str,
        audit_dir: str | Path,
        tag: str = "failed",
        scope: str | None = None,
    ) -> str | None:
        safe_step_id = step_id.replace("/", "_").replace("\\", "_")
        timestamp = int(time.time() * 1000)
        file_name = f"{timestamp}_{safe_step_id}_{tag}.png"

        dir_path = Path(audit_dir)
        dir_path.mkdir(parents=True, exist_ok=True)
        local_file_path = dir_path / file_name

        target_page = (
            self.registry.get_or_none(scope) if scope else self.current_page
        )
        if not target_page:
            logger.warning(
                f"Không có page khả dụng để chụp screenshot cho step '{step_id}'"
            )
            return None

        try:
            await target_page.screenshot(
                path=str(local_file_path), full_page=True
            )
            logger.info(f"📸 Đã lưu ảnh local: {local_file_path}")

            rel_path = f"{workflow_id}/{run_id}/{action_id}/{file_name}"
            artifact_url = await self.storage_service.upload_file(
                category="audit",
                relative_path=rel_path,
                content_or_file=local_file_path,
            )
            logger.info(f"☁️ Đã upload artifact: {artifact_url}")
            return artifact_url
        except Exception as e:
            logger.error(f"❌ Lỗi khi chụp/upload ảnh Audit cho {step_id}: {e}")
            return None

    # ================================================================
    # ROUTING
    # ================================================================

    async def _route_step(self, step: Any) -> Any:
        self._current_resolved_target = getattr(step, "resolved_target", None)
        step_obj = step.step if hasattr(step, "step") else step
        match step_obj.type:
            case "wait_for_tab":
                return await self._handle_wait_for_tab(step_obj)
            case "attach_web":
                await self.connect_cdp(
                    assign_scope=step_obj.assign_scope,
                    cdp_url=getattr(step_obj, "cdp_url", None),
                    port=getattr(step_obj, "port", None),
                    user_data_dir=getattr(step_obj, "user_data_dir", None),
                    timeout_ms=getattr(step_obj, "timeout_ms", None),
                )
                return None
            case "goto":
                return await self._handle_goto(step_obj)
            case "sleep":
                return await self._handle_sleep(step_obj)
            case "goback":
                return await self._handle_goback(step_obj)
            case "click":
                return await self._handle_click(step_obj)
            case "hover":
                return await self._handle_hover(step_obj)
            case "fill":
                return await self._handle_fill(step_obj)
            case "select":
                return await self._handle_select(step_obj)
            case "keypress":
                return await self._handle_keypress(step_obj)
            case "wait_for_element":
                return await self._handle_wait_for_element(step_obj)
            case "wait_for_url":
                return await self._handle_wait_for_url(step_obj)
            case "extract":
                return await self._handle_extract(step_obj)
            case "extract_list":
                return await self._handle_extract_list(step_obj)
            case "extract_state":
                return await self._handle_extract_state(step_obj)
            case "clipboard":
                return await self._handle_clipboard(step_obj)
            case "dialog":
                return await self._handle_dialog(step_obj)
            case "interceptor":
                return await self._handle_interceptor(step_obj)
            case _:
                raise NotImplementedError(
                    f"PlaywrightExecutor chưa hỗ trợ step type: '{step_obj.type}'"
                )

    # ================================================================
    # TAB LIFECYCLE (wait_for_tab & connect_cdp)
    # ================================================================

    async def _handle_wait_for_tab(self, step: WaitForTabStep) -> None:
        parent_page = self.registry.get(step.scope)
        context = parent_page.context
        assign_scope = step.assign_scope

        # Unbound Entity Filter: loại bỏ các Page đã gán
        assigned_pages = self.registry.all_assigned_entity_ids()

        timeout_s = step.timeout_ms / 1000.0
        start_time = time.time()
        found_page: Page | None = None

        url_regex = re.compile(step.url_pattern) if step.url_pattern else None
        title_regex = re.compile(step.title_pattern) if step.title_pattern else None

        while time.time() - start_time < timeout_s:
            candidate_pages = [
                p
                for p in getattr(context, "pages", [])
                if p not in assigned_pages
                and not (hasattr(p, "is_closed") and p.is_closed())
            ]

            for p in candidate_pages:
                p_url = getattr(p, "url", "") or ""
                if url_regex and not url_regex.search(p_url):
                    continue

                if title_regex:
                    try:
                        p_title = await p.title()
                    except Exception:
                        p_title = ""
                    if not title_regex.search(p_title):
                        continue

                found_page = p
                break

            if found_page:
                break
            await asyncio.sleep(0.3)

        if not found_page:
            raise ExecutorLogicError(
                message=(
                    f"Hết thời gian chờ {step.timeout_ms}ms cho tab mới trong BrowserContext của '{step.scope}' "
                    f"(URL: {step.url_pattern}, Title: {step.title_pattern})."
                ),
                error_code="PW_TIMEOUT",
            )

        if hasattr(found_page, "bring_to_front"):
            await found_page.bring_to_front()

        # Đăng ký và chuyển con trỏ hiện tại sang tab mới
        self.registry.register(assign_scope, found_page, entity_id=found_page)
        self.current_page = found_page
        self.resolver = PlaywrightLocatorResolver(found_page)
        logger.info(
            f"📑 Gán thành công tab mới vào Scope '{assign_scope}' (URL: {getattr(found_page, 'url', '')})"
        )

    async def connect_cdp(
        self,
        assign_scope: str,
        cdp_url: str | None = None,
        port: int | None = None,
        user_data_dir: str | Path | None = None,
        timeout_ms: int | None = None,
    ) -> Page:
        if not cdp_url:
            if (port is None or port == 0) and user_data_dir:
                port = PlaywrightSession.resolve_devtools_active_port(
                    user_data_dir
                )
            if port:
                cdp_url = f"http://127.0.0.1:{port}"
            else:
                raise ValueError(
                    "❌ Không thể xác định CDP endpoint. Cần cung cấp cdp_url, port hoặc user_data_dir."
                )

        from playwright.async_api import async_playwright

        if not self._playwright_context_manager:
            self._playwright_context_manager = async_playwright()
            pw = await self._playwright_context_manager.start()
        else:
            pw = await self._playwright_context_manager

        timeout_sec = (timeout_ms / 1000.0) if timeout_ms else 15.0
        start_time = time.time()
        last_error = None
        browser = None
        while time.time() - start_time < timeout_sec:
            try:
                browser = await pw.chromium.connect_over_cdp(cdp_url)
                break
            except Exception as e:
                last_error = e
                await asyncio.sleep(0.5)

        if not browser:
            raise ExecutorLogicError(
                message=f"Không thể kết nối đến Chrome qua CDP tại {cdp_url} sau {timeout_sec}s: {last_error}",
                error_code="CDP_CONNECT_FAILED",
            )

        if browser not in self._connected_browsers:
            self._connected_browsers.append(browser)

        contexts = browser.contexts
        if contexts:
            context = contexts[0]
            pages = context.pages
            attached_page = pages[0] if pages else await context.new_page()
        else:
            context = await browser.new_context()
            attached_page = await context.new_page()

        self.registry.register(assign_scope, attached_page, entity_id=attached_page)
        self.current_page = attached_page
        self.resolver = PlaywrightLocatorResolver(attached_page)
        self.session = PlaywrightSession(
            active_page=attached_page, browser_context=context, browser=browser
        )
        return attached_page

    async def cleanup_session(self) -> None:
        """
        Thu hồi tài nguyên (GC theo Blueprint Session).
        Đóng toàn bộ các kết nối CDP trình duyệt và Playwright context.
        """
        for b in self._connected_browsers:
            try:
                await b.close()
            except Exception as e:
                logger.debug(f"Lỗi khi đóng browser CDP: {e}")
        self._connected_browsers.clear()

        if self._playwright_context_manager:
            try:
                pw = await self._playwright_context_manager
                await pw.stop()
            except Exception:
                pass
            self._playwright_context_manager = None

        self.registry.clear()
        self.current_page = None
        self.session = None
        logger.info("🧹 Đã dọn dẹp sạch sẽ tài nguyên PlaywrightExecutor cho session.")

    # ================================================================
    # NGUYÊN VẸN 100% CÁC THAO TÁC CỐT LÕI TRÊN CON TRỎ self.current_page
    # ================================================================

    def _get_page(self) -> Page:
        if not self.current_page:
            raise ExecutorLogicError(
                message="Chưa có trang Web nào đang active.",
                error_code="PW_CRASH",
            )
        return self.current_page

    def _resolve_step_locator(self, step: Any, target: Any = None) -> Locator:
        resolved = (
            target
            or getattr(step, "resolved_target", None)
            or getattr(self, "_current_resolved_target", None)
        )
        if not resolved or not getattr(resolved, "dom", None):
            cand = getattr(step, "target", None)
            if cand and not isinstance(cand, str) and getattr(cand, "dom", None):
                resolved = cand

        if resolved and getattr(resolved, "dom", None):
            return self.resolver.resolve(resolved.dom)
        raise ExecutorLogicError(
            message=f"Step '{getattr(step, 'step_id', '')}' không có cấu hình DOM selector hợp lệ để Playwright thực thi.",
            error_code="INVALID_STEP_TARGET",
        )

    async def _handle_goto(self, step: GotoStep) -> None:
        page = self._get_page()
        timeout_ms = step.timeout_ms
        wait_until = getattr(step, "wait_until", "domcontentloaded")
        await page.goto(
            url=step.target_url, timeout=timeout_ms, wait_until=wait_until
        )

    async def _handle_sleep(self, step: SleepStep) -> None:
        if self.current_page:
            await self.current_page.wait_for_timeout(step.timeout_ms)
        else:
            await asyncio.sleep(step.timeout_ms / 1000.0)

    async def _handle_goback(self, step: GobackStep) -> None:
        page = self._get_page()
        for _ in range(step.num_steps):
            await page.go_back()

    async def _handle_click(self, step: ClickStep, target: Any = None) -> None:
        locator = self._resolve_step_locator(step, target=target)
        await locator.click(
            force=step.force_interaction, timeout=step.timeout_ms
        )

    async def _handle_hover(self, step: HoverStep, target: Any = None) -> None:
        locator = self._resolve_step_locator(step, target=target)
        await locator.hover(
            force=step.force_interaction, timeout=step.timeout_ms
        )

    async def _handle_fill(self, step: FillStep, target: Any = None) -> None:
        locator = self._resolve_step_locator(step, target=target)
        if step.typing_delay_ms > 0:
            await locator.clear(timeout=step.timeout_ms)
            await locator.press_sequentially(
                step.input_value,
                delay=step.typing_delay_ms,
                force=step.force_interaction,
                timeout=step.timeout_ms,
            )
        else:
            await locator.fill(
                step.input_value,
                force=step.force_interaction,
                timeout=step.timeout_ms,
            )

    async def _handle_select(self, step: SelectStep, target: Any = None) -> None:
        locator = self._resolve_step_locator(step, target=target)
        await locator.select_option(
            step.option_value,
            force=step.force_interaction,
            timeout=step.timeout_ms,
        )

    async def _handle_keypress(self, step: KeyPressStep, target: Any = None) -> None:
        page = self._get_page()
        resolved = (
            target
            or getattr(step, "resolved_target", None)
            or getattr(self, "_current_resolved_target", None)
        )
        if not resolved or not getattr(resolved, "dom", None):
            cand = getattr(step, "target", None)
            if cand and not isinstance(cand, str) and getattr(cand, "dom", None):
                resolved = cand

        if resolved and getattr(resolved, "dom", None):
            locator = self._resolve_step_locator(step, target=resolved)
            for key in step.keys:
                await locator.press(
                    key,
                    force=step.force_interaction,
                    timeout=step.timeout_ms,
                )
                if step.delay_between_keys_ms > 0:
                    await asyncio.sleep(step.delay_between_keys_ms / 1000.0)
        else:
            for key in step.keys:
                await page.keyboard.press(key)
                if step.delay_between_keys_ms > 0:
                    await asyncio.sleep(step.delay_between_keys_ms / 1000.0)

    async def _handle_wait_for_element(self, step: WaitForElementStep, target: Any = None) -> None:
        locator = self._resolve_step_locator(step, target=target)
        await locator.wait_for(state=step.state, timeout=step.timeout_ms)

    async def _handle_wait_for_url(self, step: WaitForUrlStep) -> None:
        page = self._get_page()
        await page.wait_for_url(step.url_pattern, timeout=step.timeout_ms)

    async def _handle_extract(self, step: ExtractStep, target: Any = None) -> str | None:
        locator = self._resolve_step_locator(step, target=target)
        await locator.wait_for(state="attached", timeout=step.timeout_ms)

        target_obj = step.extract_target
        if target_obj.target_type == "text":
            return await locator.inner_text()
        elif target_obj.target_type == "attribute":
            if not target_obj.attribute_name:
                raise ExecutorLogicError(
                    message="attribute_name must be provided for attribute extraction.",
                    error_code="EXTRACT_FAILED",
                )
            val = await locator.get_attribute(
                target_obj.attribute_name, timeout=step.timeout_ms
            )
            return val.strip() if val else None

    async def _handle_extract_list(self, step: ExtractListStep, target: Any = None) -> list[str]:
        locator = self._resolve_step_locator(step, target=target)
        element_count = await locator.count()

        if element_count == 0:
            if step.allow_empty:
                return []
            raise ExecutorLogicError(
                message=f"Không tìm thấy phần tử nào cho locator: {getattr(step, 'target', '')}",
                error_code="EXTRACT_FAILED",
            )

        target = step.extract_target
        if target.target_type == "text":
            return await locator.all_inner_texts()
        elif target.target_type == "attribute":
            if not target.attribute_name:
                raise ExecutorLogicError(
                    message="attribute_name must be provided for attribute extraction.",
                    error_code="EXTRACT_FAILED",
                )
            try:
                return await locator.evaluate_all(
                    f"(elements) => elements.map(e => e.getAttribute('{target.attribute_name}'))"
                )
            except Exception as e:
                raise ExecutorLogicError(
                    message=f"Lỗi khi trích xuất danh sách thuộc tính: {e!s}",
                    error_code="EXTRACT_FAILED",
                )

    async def _handle_extract_state(self, step: ExtractStateStep) -> dict[str, Any]:
        page = self._get_page()
        result = {}

        for target in step.extract_targets:
            val = None
            if target.state_type == "url":
                val = page.url
            elif target.state_type == "cookie":
                cookies = await page.context.cookies()
                if target.key_name:
                    val = next(
                        (
                            c["value"]
                            for c in cookies
                            if c["name"] == target.key_name
                        ),
                        None,
                    )
                else:
                    val = {c["name"]: c["value"] for c in cookies}
            elif target.state_type == "local_storage":
                if not target.key_name:
                    raise ExecutorLogicError(
                        message="key_name must be provided for local_storage extraction.",
                        error_code="EXTRACT_FAILED",
                    )
                try:
                    val = await page.evaluate(
                        f"window.localStorage.getItem('{target.key_name}')"
                    )
                except Exception as e:
                    raise ExecutorLogicError(
                        f"Lỗi đọc local_storage: {e}", "EXTRACT_FAILED"
                    )
            elif target.state_type == "session_storage":
                if not target.key_name:
                    raise ExecutorLogicError(
                        message="key_name must be provided for session_storage extraction.",
                        error_code="EXTRACT_FAILED",
                    )
                try:
                    val = await page.evaluate(
                        f"window.sessionStorage.getItem('{target.key_name}')"
                    )
                except Exception as e:
                    raise ExecutorLogicError(
                        f"Lỗi đọc session_storage: {e}", "EXTRACT_FAILED"
                    )
            elif target.state_type == "javascript":
                if not target.key_name:
                    raise ExecutorLogicError(
                        message="key_name must be provided for javascript extraction.",
                        error_code="EXTRACT_FAILED",
                    )
                try:
                    val = await page.evaluate(f"() => {target.key_name}")
                except Exception as e:
                    raise ExecutorLogicError(
                        message=f"Thực thi Javascript thất bại: {e!s}",
                        error_code="EXTRACT_FAILED",
                    )

            result[target.alias] = val

        return result

    async def _handle_clipboard(self, step: ClipboardStep) -> str | None:
        clipboard_mode = step.mode

        if self.current_page:
            try:
                if clipboard_mode == "write":
                    if not step.text_value:
                        raise ExecutorLogicError(
                            message="text_value must be provided for clipboard write action.",
                            error_code="MISSING_INPUT",
                        )
                    await self.current_page.evaluate(
                        "async (text) => await navigator.clipboard.writeText(text)",
                        step.text_value,
                    )
                    return None
                elif clipboard_mode == "read":
                    clipboard_text = await self.current_page.evaluate(
                        "async () => await navigator.clipboard.readText()"
                    )
                    return clipboard_text
            except ExecutorLogicError:
                raise
            except Exception as e:
                raise ExecutorLogicError(
                    message=f"Clipboard action failed: {e!s}.",
                    error_code="CLIPBOARD_DENIED",
                )
        else:
            import pyperclip
            if clipboard_mode == "write":
                if not step.text_value:
                    raise ExecutorLogicError(
                        message="text_value must be provided for clipboard write action.",
                        error_code="MISSING_INPUT",
                    )
                pyperclip.copy(step.text_value)
                return None
            else:
                return pyperclip.paste()

    async def _handle_dialog(self, step: DialogStep) -> None:
        page = self._get_page()

        async def dialog_handler(dialog):
            is_match = True
            if step.expected_text:
                is_match = step.expected_text in dialog.message

            if is_match:
                if step.response == "accept":
                    if step.prompt_text and dialog.type == "prompt":
                        await dialog.accept(step.prompt_text)
                    else:
                        await dialog.accept()
                elif step.response == "dismiss":
                    await dialog.dismiss()

            if not is_match:
                error_msg = (
                    f"Cảnh báo bảo mật: Nội dung Dialog không khớp! "
                    f"Mong đợi có chứa: '{step.expected_text}', Thực tế nhận được: '{dialog.message}'"
                )
                if step.on_mismatch == "dismiss_and_continue":
                    await dialog.dismiss()
                elif step.on_mismatch == "dismiss_and_fail":
                    await dialog.dismiss()
                    raise ExecutorLogicError(
                        message=error_msg, error_code="DIALOG_MISMATCH"
                    )
                elif step.on_mismatch == "fail":
                    raise ExecutorLogicError(
                        message=error_msg, error_code="DIALOG_MISMATCH"
                    )

        page.once("dialog", dialog_handler)

    async def _handle_interceptor(self, step: InterceptorStep, target: Any = None) -> None:
        page = self._get_page()
        locator = self._resolve_step_locator(step, target=target)

        async def handler_callback():
            if step.behavior == "click":
                await locator.click()
            elif step.behavior == "hide":
                await locator.evaluate("el => el.style.display = 'none'")
            elif step.behavior == "remove":
                await locator.evaluate("el => el.remove()")

        await page.add_locator_handler(
            locator,
            handler_callback,
            times=step.times if step.times > 0 else None,
        )
