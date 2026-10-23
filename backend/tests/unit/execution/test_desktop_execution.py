import os
import subprocess
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
    StartupProbe,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppClickStep,
    AppExtractStep,
    AppFillStep,
    AppLaunchStep,
    WaitForWindowStep,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
    UiaNode,
    UiaProtocolSelector,
)
from backend.app.domains.execution.domain.bijective_registry import (
    BijectiveRegistry,
)
from backend.app.domains.execution.domain.exceptions import ExecutorLogicError
from backend.app.domains.execution.infrastructure.windows_desktop.desktop_executor import (
    DesktopExecutor,
    DesktopInstance,
)
from backend.app.domains.execution.infrastructure.windows_desktop.desktop_locator_resolver import (
    DesktopLocatorResolver,
    ResolvedDesktopElement,
)
from backend.app.domains.execution.infrastructure.windows_desktop.os_probes import (
    OSProbes,
)


class TestBijectiveRegistry:
    def test_register_and_get(self):
        registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(name="TestRegistry")
        instance = DesktopInstance(scope="app_main", hwnd=1001, pid=5001)
        registry.register("app_main", instance, entity_id=1001)

        assert registry.has("app_main") is True
        assert registry.get("app_main") == instance
        assert 1001 in registry.all_assigned_entity_ids()

    def test_duplicate_scope_raises(self):
        registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(name="TestRegistry")
        instance1 = DesktopInstance(scope="app_main", hwnd=1001, pid=5001)
        instance2 = DesktopInstance(scope="app_main", hwnd=1002, pid=5002)
        registry.register("app_main", instance1, entity_id=1001)

        with pytest.raises(ExecutorLogicError) as exc_info:
            registry.register("app_main", instance2, entity_id=1002)
        assert exc_info.value.error_code == "SCOPE_ALREADY_EXISTS"

    def test_duplicate_entity_id_raises(self):
        registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(name="TestRegistry")
        instance1 = DesktopInstance(scope="app_1", hwnd=1001, pid=5001)
        instance2 = DesktopInstance(scope="app_2", hwnd=1001, pid=5001)
        registry.register("app_1", instance1, entity_id=1001)

        with pytest.raises(ExecutorLogicError) as exc_info:
            registry.register("app_2", instance2, entity_id=1001)
        assert exc_info.value.error_code == "SCOPE_ALREADY_EXISTS"

    def test_get_nonexistent_scope_raises(self):
        registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(name="TestRegistry")
        with pytest.raises(ExecutorLogicError) as exc_info:
            registry.get("non_existent")
        assert exc_info.value.error_code == "SCOPE_NOT_FOUND"

    def test_unregister_and_unbound_filter(self):
        registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(name="TestRegistry")
        instance = DesktopInstance(scope="dialog_1", hwnd=2002, pid=5001)
        registry.register("dialog_1", instance, entity_id=2002)
        assert 2002 in registry.all_assigned_entity_ids()

        unregistered = registry.unregister("dialog_1")
        assert unregistered == instance
        assert 2002 not in registry.all_assigned_entity_ids()
        assert registry.has("dialog_1") is False


class TestOSProbes:
    def test_is_hung_app_window_zero(self):
        assert OSProbes.is_hung_app_window(0) is False
        assert OSProbes.is_hung_app_window(-1) is False

    def test_is_hung_app_window_mocked(self):
        with patch("ctypes.windll.user32.IsHungAppWindow", return_value=1):
            assert OSProbes.is_hung_app_window(12345) is True

        with patch("ctypes.windll.user32.IsHungAppWindow", return_value=0):
            assert OSProbes.is_hung_app_window(12345) is False

    def test_wait_for_input_idle_invalid_pid(self):
        assert OSProbes.wait_for_input_idle(0) is True
        assert OSProbes.wait_for_input_idle(-1) is True

    def test_is_process_running(self):
        current_pid = os.getpid()
        assert OSProbes.is_process_running(current_pid) is True
        assert OSProbes.is_process_running(99999999) is False


class TestDesktopLocatorResolver:
    def test_build_uia_criteria(self):
        node = UiaNode(
            automation_id="txtSearch",
            control_type="Edit",
            class_name="TextBox",
            name="Search",
            index=1,
        )
        criteria = DesktopLocatorResolver._build_uia_criteria(node)
        assert criteria["auto_id"] == "txtSearch"
        assert criteria["control_type"] == "Edit"
        assert criteria["class_name"] == "TextBox"
        assert criteria["title"] == "Search"
        assert criteria["found_index"] == 1

    def test_resolve_uia_path(self):
        resolver = DesktopLocatorResolver()
        mock_window = MagicMock()
        mock_child = MagicMock()
        mock_wrapper = MagicMock()
        mock_child.wrapper_object.return_value = mock_wrapper
        mock_window.child_window.return_value = mock_child

        resolver._uia_desktop.window = MagicMock(return_value=mock_window)

        path = [
            UiaNode(name="Main Window", control_type="Window"),
            UiaNode(automation_id="btnSubmit", control_type="Button"),
        ]

        resolved = resolver._resolve_uia_path(path, target_id="btn_submit")

        assert resolved is not None
        assert resolved.wrapper == mock_wrapper
        assert resolved.backend == "uia"
        assert resolved.target_id == "btn_submit"

    def test_resolve_uia_path_with_hwnd_context(self):
        resolver = DesktopLocatorResolver()
        mock_window = MagicMock()
        mock_child = MagicMock()
        mock_wrapper = MagicMock()
        mock_child.wrapper_object.return_value = mock_wrapper
        mock_window.child_window.return_value = mock_child

        resolver._uia_desktop.window = MagicMock(return_value=mock_window)

        path = [
            UiaNode(name="Main Window", control_type="Window"),
            UiaNode(automation_id="btnSubmit", control_type="Button"),
        ]

        resolved = resolver._resolve_uia_path(path, target_id="btn_submit", hwnd=12345)

        assert resolved is not None
        resolver._uia_desktop.window.assert_called_once_with(handle=12345)

    def test_resolve_app_target_via_protocol(self):
        resolver = DesktopLocatorResolver()
        mock_wrapper = MagicMock()
        resolver._resolve_uia_path = MagicMock(
            return_value=ResolvedDesktopElement(
                wrapper=mock_wrapper, backend="uia", target_id="btn_login"
            )
        )

        target = AppTarget(
            target_id="btn_login",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="btnLogin", control_type="Button")],
            ),
        )

        resolved = resolver.resolve(target)
        assert resolved.wrapper == mock_wrapper
        assert resolved.target_id == "btn_login"

    def test_resolve_app_target_fallback_to_vision(self):
        mock_vision = MagicMock()
        mock_vision.find_template = AsyncMock(return_value=(150, 250))

        resolver = DesktopLocatorResolver(vision_engine=mock_vision)
        resolver._resolve_uia_path = MagicMock(side_effect=Exception("UIA not found"))

        from backend.app.domains.compiler.domain.schemas.steps.common.target_primitives import (
            ImageSelector,
        )

        target = AppTarget(
            target_id="btn_icon",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="btnFake", control_type="Button")],
            ),
            image=ImageSelector(template_image_path="icons/btn.png", confidence=0.8),
            search_order=["protocol", "image"],
        )

        with patch("PIL.ImageGrab.grab"):
            resolved = resolver.resolve(target)
            assert resolved.coords == (150, 250)
            assert resolved.backend == "vision"

    def test_resolve_app_target_not_found_raises(self):
        resolver = DesktopLocatorResolver()
        resolver._resolve_uia_path = MagicMock(side_effect=Exception("Element missing"))

        target = AppTarget(
            target_id="missing_btn",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="none", control_type="Button")],
            ),
            search_order=["protocol"],
        )

        with pytest.raises(ExecutorLogicError) as exc_info:
            resolver.resolve(target)
        assert exc_info.value.error_code == "ELEMENT_NOT_FOUND"


class TestResolvedDesktopElement:
    def test_click_on_wrapper(self):
        wrapper = MagicMock()
        element = ResolvedDesktopElement(wrapper=wrapper)

        element.click(button="left", double=False)
        wrapper.click_input.assert_called_once_with(button="left")

        element.click(button="left", double=True)
        wrapper.double_click_input.assert_called_once_with(button="left")

    def test_click_on_coords(self):
        element = ResolvedDesktopElement(coords=(100, 200), backend="vision")
        with patch("pywinauto.mouse.click") as mock_click:
            element.click(button="left", double=False)
            mock_click.assert_called_once_with(button="left", coords=(100, 200))

    def test_fill_on_wrapper(self):
        wrapper = MagicMock()
        element = ResolvedDesktopElement(wrapper=wrapper)

        element.fill("Test Content", clear_first=True, typing_delay_ms=0)
        wrapper.set_edit_text.assert_any_call("")
        wrapper.set_edit_text.assert_called_with("Test Content")

    def test_get_text_on_wrapper(self):
        wrapper = MagicMock()
        wrapper.window_text.return_value = "Dashboard Overview"
        element = ResolvedDesktopElement(wrapper=wrapper)

        assert element.get_text() == "Dashboard Overview"

    def test_get_attribute(self):
        wrapper = MagicMock()
        wrapper.element_info.name = "My Button"
        wrapper.get_value.return_value = "123"
        wrapper.is_checked.return_value = True

        element = ResolvedDesktopElement(wrapper=wrapper)
        assert element.get_attribute("name") == "My Button"
        assert element.get_attribute("value") == "123"
        assert element.get_attribute("is_checked") is True


class TestDesktopExecutor:
    @pytest.fixture
    def mock_resolver(self):
        return MagicMock(spec=DesktopLocatorResolver)

    @pytest.fixture
    def executor(self, mock_resolver):
        exec_instance = DesktopExecutor(resolver=mock_resolver)
        # Pre-register app_main scope for UI tests
        exec_instance.registry.register(
            "app_main",
            DesktopInstance(scope="app_main", hwnd=1234, pid=5678, title="Test Window"),
            entity_id=1234,
        )
        return exec_instance

    @pytest.mark.asyncio
    async def test_execute_click_step(self, executor, mock_resolver):
        mock_elem = MagicMock(spec=ResolvedDesktopElement)
        mock_resolver.resolve.return_value = mock_elem

        step = AppClickStep(
            type="app_click",
            step_id="s_click",
            scope="app_main",
            target="BTN_SUBMIT",
            button="left",
        )
        resolved_target = AppTarget(
            target_id="BTN_SUBMIT",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="submitBtn", control_type="Button")],
            ),
        )
        dto = ExecutableStepDTO(step=step, resolved_target=resolved_target)

        with patch("backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.bring_window_to_front") as mock_bring:
            result = await executor.execute_step(dto)

            assert result.status == "SUCCESS"
            assert result.duration_ms > 0
            mock_bring.assert_called_once_with(1234)
            mock_resolver.resolve.assert_called_once_with(resolved_target, hwnd=1234)
            mock_elem.click.assert_called_once_with(button="left", double=False)

    @pytest.mark.asyncio
    async def test_execute_fill_step(self, executor, mock_resolver):
        mock_elem = MagicMock(spec=ResolvedDesktopElement)
        mock_resolver.resolve.return_value = mock_elem

        step = AppFillStep(
            type="app_fill",
            step_id="s_fill",
            scope="app_main",
            target="TXT_USER",
            input_value="admin",
            clear_first=True,
        )
        resolved_target = AppTarget(
            target_id="TXT_USER",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="userInput", control_type="Edit")],
            ),
        )
        dto = ExecutableStepDTO(step=step, resolved_target=resolved_target)

        result = await executor.execute_step(dto)

        assert result.status == "SUCCESS"
        mock_elem.fill.assert_called_once_with(
            value="admin", clear_first=True, typing_delay_ms=0
        )

    @pytest.mark.asyncio
    async def test_execute_extract_step(self, executor, mock_resolver):
        mock_elem = MagicMock(spec=ResolvedDesktopElement)
        mock_elem.get_attribute.return_value = "Order #9923"
        mock_resolver.resolve.return_value = mock_elem

        step = AppExtractStep(
            type="app_extract",
            step_id="s_ext",
            scope="app_main",
            target="LBL_ORDER",
            extract_target="text",
        )
        resolved_target = AppTarget(
            target_id="LBL_ORDER",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[UiaNode(automation_id="lblOrder", control_type="Text")],
            ),
        )
        dto = ExecutableStepDTO(step=step, resolved_target=resolved_target)

        result = await executor.execute_step(dto)

        assert result.status == "SUCCESS"
        assert result.extracted_data == "Order #9923"

    @pytest.mark.asyncio
    async def test_execute_missing_scope_fails(self, executor):
        # Step có scope chưa được khởi tạo
        step = AppClickStep(
            type="app_click",
            step_id="s_click_unregistered",
            scope="app_unknown",
            target="BTN_X",
        )
        dto = ExecutableStepDTO(
            step=step,
            resolved_target=AppTarget(
                target_id="BTN_X",
                protocol=UiaProtocolSelector(
                    engine="uia",
                    path=[UiaNode(name="X", control_type="Button")],
                ),
            ),
        )

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "SCOPE_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_execute_wait_for_window_with_unbound_filter(self, executor):
        # app_main đã chiếm HWND 1234
        # Window mới xuất hiện có HWND 9999
        step = WaitForWindowStep(
            type="wait_for_window",
            step_id="w_win",
            scope="app_main",
            assign_scope="dialog_confirm",
            title_pattern="Confirm Dialog.*",
            timeout_ms=1000,
        )
        dto = ExecutableStepDTO(step=step)

        with patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.find_window_by_criteria",
            return_value=9999,
        ) as mock_find, patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.is_hung_app_window",
            return_value=False,
        ), patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.bring_window_to_front",
        ), patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.get_window_info",
            return_value={"hwnd": 9999, "title": "Confirm Dialog - Warning", "pid": 5678},
        ):
            result = await executor.execute_step(dto)

            assert result.status == "SUCCESS"
            # Kiểm tra find_window_by_criteria nhận excluded_hwnds={1234}
            mock_find.assert_called_with(
                title_pattern="Confirm Dialog.*",
                pid=5678,
                excluded_hwnds={1234},
                min_width=200,
                min_height=150,
                require_title=True,
            )
            # Kiểm tra registry đã có dialog_confirm
            assert executor.registry.has("dialog_confirm") is True
            assert executor.registry.get("dialog_confirm").hwnd == 9999

    @pytest.mark.asyncio
    async def test_execute_launch_app_not_found(self, executor):
        step = AppLaunchStep(
            type="app_launch",
            step_id="s_launch",
            launch_config="CFG",
            assign_scope="app_new",
        )
        launch_cfg = AppLaunchConfig(
            config_id="CFG",
            command=["non_existent_program_xyz_123.exe"],
        )
        dto = ExecutableStepDTO(step=step, resolved_launch_config=launch_cfg)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "APP_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_execute_step_unsupported_raises(self, executor):
        mock_step = MagicMock()
        mock_step.type = "unsupported_desktop_step"
        mock_step.scope = "app_main"
        dto = ExecutableStepDTO(step=mock_step)

        result = await executor.execute_step(dto)

        assert result.status == "FAILED"
        assert result.error_code == "UNKNOWN_ERROR"

    def test_cleanup_session_closes_windows_and_spawned_processes(self, executor):
        # Đăng ký 2 scope vào registry
        instance1 = DesktopInstance(scope="app_1", hwnd=1001, pid=2001)
        instance2 = DesktopInstance(scope="app_2", hwnd=1002, pid=2002)
        executor.registry.register("app_1", instance1, entity_id=1001)
        executor.registry.register("app_2", instance2, entity_id=1002)

        # Giả lập spawned process
        mock_proc = MagicMock()
        mock_proc.poll.return_value = None
        executor._spawned_processes.append(mock_proc)

        with patch("backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.close_window") as mock_close:
            executor.cleanup_session()

            # Kiểm tra gọi close_window cho cả 3 HWND (app_main đã pre-register, app_1, app_2)
            assert mock_close.call_count == 3
            mock_close.assert_any_call(1234)
            mock_close.assert_any_call(1001)
            mock_close.assert_any_call(1002)

            # Kiểm tra terminate tiến trình do bot spawn
            mock_proc.terminate.assert_called_once()

            # Kiểm tra dọn dẹp sạch registry và process
            assert executor.registry.all_assigned_scopes() == []
            assert executor._spawned_processes == []

    @pytest.mark.asyncio
    async def test_find_window_by_criteria_with_size_filter(self):
        """Kiểm tra OSProbes.find_window_by_criteria loại bỏ window quá nhỏ hoặc title rỗng."""
        with patch("win32gui.IsWindowVisible", return_value=True), patch(
            "win32gui.GetWindowRect"
        ) as mock_rect, patch("win32gui.GetWindowText") as mock_text, patch(
            "win32process.GetWindowThreadProcessId", return_value=(0, 9999)
        ), patch(
            "win32gui.EnumWindows"
        ) as mock_enum:

            # Giả lập EnumWindows gọi callback với 2 HWND:
            # HWND 101: 100x100 (nhỏ hơn min_width 300) -> bị loại
            # HWND 102: 800x600, title="Cisco Packet Tracer" -> hợp lệ
            def fake_enum(callback, extra):
                mock_rect.side_effect = lambda hwnd: (0, 0, 100, 100) if hwnd == 101 else (0, 0, 800, 600)
                mock_text.side_effect = lambda hwnd: "Splash" if hwnd == 101 else "Cisco Packet Tracer"
                if callback(101, extra):
                    callback(102, extra)

            mock_enum.side_effect = fake_enum

            found = OSProbes.find_window_by_criteria(
                min_width=300,
                min_height=200,
                require_title=True,
                title_pattern=".*Cisco Packet Tracer.*",
            )
            assert found == 102

    @pytest.mark.asyncio
    async def test_activate_scope_context_self_healing(self, executor):
        """Kiểm tra _activate_scope_context tự phục hồi khi HWND cũ bị ẩn/chết."""
        # Scope ban đầu có HWND 1234 (đã đăng ký trong fixture)
        # Giả lập win32gui.IsWindowVisible(1234) = False (cửa sổ Splash cũ đã tắt)
        # Giả lập self-healing tìm thấy HWND mới 5555
        step = AppClickStep(
            type="app_click",
            step_id="s_click",
            scope="app_main",
            target="dummy_target",
            button="left",
        )
        dto = ExecutableStepDTO(step=step)

        with patch("win32gui.IsWindow", return_value=True), patch(
            "win32gui.IsWindowVisible", side_effect=lambda hwnd: hwnd == 5555
        ), patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.find_window_by_criteria",
            return_value=5555,
        ) as mock_heal, patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.bring_window_to_front"
        ) as mock_bring, patch(
            "backend.app.domains.execution.infrastructure.windows_desktop.os_probes.OSProbes.get_window_info",
            return_value={"hwnd": 5555, "title": "Main Window Restored", "pid": 5678},
        ):
            executor._activate_scope_context(dto)

            # Đảm bảo self-healing đã kích hoạt và cập nhật HWND mới
            assert executor.active_hwnd == 5555
            assert executor.registry.get("app_main").hwnd == 5555
            mock_bring.assert_called_with(5555)
