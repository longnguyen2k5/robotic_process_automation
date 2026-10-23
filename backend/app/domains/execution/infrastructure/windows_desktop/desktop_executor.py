import asyncio
from dataclasses import dataclass
import logging
import os
import subprocess
import time
from typing import Any

import psutil

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppClearStep,
    AppClickStep,
    AppExtractStep,
    AppFillStep,
    AppHoverStep,
    AppKeyPressStep,
    AppLaunchStep,
    AppWaitForElementStep,
    WaitForWindowStep,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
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
from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.domain.bijective_registry import (
    BijectiveRegistry,
)
from backend.app.domains.execution.domain.exceptions import (
    ErrorMapper,
    ExecutorLogicError,
)
from backend.app.infrastructure.storage.base_storage import BaseStorageService
from backend.app.domains.execution.infrastructure.windows_desktop.desktop_locator_resolver import (
    DesktopLocatorResolver,
    ResolvedDesktopElement,
)
from backend.app.domains.execution.infrastructure.windows_desktop.os_probes import (
    OSProbes,
)

logger = logging.getLogger("DesktopExecutor")


@dataclass
class DesktopInstance:
    """Đại diện cho một thể hiện ứng dụng Desktop hoặc Window đang hoạt động."""

    scope: str
    hwnd: int
    pid: int
    process_name: str | None = None
    title: str | None = None
    proc: subprocess.Popen | None = None


class DesktopExecutor(BaseExecutor[ResolvedDesktopElement]):
    """
    Worker thực thi vật lý cho nền tảng Windows Desktop theo kiến trúc Context-Aware Multi-App.
    
    Nguyên tắc hoạt động:
    1. Quản lý ánh xạ 1-1 giữa Scope Alias và DesktopInstance (HWND/PID) qua BijectiveRegistry.
    2. Zero Defaults: Mọi UI step bắt buộc phải có `scope`. Auto-focus cửa sổ tương ứng lên foreground.
    3. Unbound Entity Filter: Khi mở app mới hoặc wait_for_window, tự động loại trừ 100% các HWND đã gán.
    4. Không có step switch thủ công. Định tuyến hành động dựa trên `scope` của từng step.
    """

    def __init__(
        self,
        resolver: BaseLocatorResolver[ResolvedDesktopElement] | None = None,
        vision_engine: BaseVisionEngine | None = None,
        storage_service: BaseStorageService | None = None,
    ):
        self.resolver = resolver or DesktopLocatorResolver(
            vision_engine=vision_engine, storage_service=storage_service
        )
        self.storage_service = storage_service
        self.registry: BijectiveRegistry[DesktopInstance] = BijectiveRegistry(
            name="WindowsDesktopRegistry"
        )
        self._spawned_processes: list[subprocess.Popen] = []

    async def execute_step(
        self, executable_step: ExecutableStepDTO
    ) -> ExecutorResultDTO:
        start_time = time.perf_counter()
        try:
            # 1. Chuyển con trỏ active_hwnd sang scope của step
            self._activate_scope_context(executable_step)

            # 2. Định tuyến thực thi trên con trỏ hiện tại
            extracted_data = await self._route_step(executable_step)
            return ExecutorResultDTO(
                status="SUCCESS",
                duration_ms=(time.perf_counter() - start_time) * 1000.0,
                extracted_data=extracted_data,
            )
        except Exception as e:
            return ExecutorResultDTO(
                status="FAILED",
                duration_ms=(time.perf_counter() - start_time) * 1000.0,
                error_code=ErrorMapper.get_error_code(e),
                error_message=str(e),
            )

    def cleanup_session(self) -> None:
        """
        Thu hồi tài nguyên (GC theo Blueprint Session).
        Đóng toàn bộ các cửa sổ/app đã đăng ký trong registry bằng WM_CLOSE
        và dọn dẹp các tiến trình do bot spawn.
        """
        for scope in self.registry.all_assigned_scopes():
            instance = self.registry.get_or_none(scope)
            if instance and instance.hwnd and instance.hwnd > 0:
                OSProbes.close_window(instance.hwnd)
                if instance.pid and instance.pid > 0:
                    try:
                        OSProbes.kill_process_tree(instance.pid, timeout_s=1.0)
                    except Exception:
                        pass

        for proc in self._spawned_processes:
            try:
                if proc.poll() is None:
                    proc.terminate()
            except Exception:
                pass

        self._spawned_processes.clear()
        self.registry.clear()
        self.active_hwnd = 0
        self.active_pid = 0
        logger.info("🧹 Đã dọn dẹp sạch sẽ tài nguyên DesktopExecutor cho session.")

    def _activate_scope_context(self, step_dto: ExecutableStepDTO) -> None:
        """
        Cập nhật con trỏ self.active_hwnd và self.active_pid theo step.scope trước khi thực thi.
        Nếu là app_launch hoặc wait_for_window thì bỏ qua vì các step này tự tạo context mới.
        Áp dụng cơ chế Self-Healing Scope nếu HWND đã đăng ký bị ẩn hoặc hủy (như Splash Screen tắt).
        """
        step_obj = step_dto.step if hasattr(step_dto, "step") else step_dto
        step_type = getattr(step_obj, "type", "")
        if step_type in ("app_launch", "wait_for_window"):
            return

        scope = getattr(step_dto, "scope", None) or getattr(step_obj, "scope", None)
        if not scope:
            raise ExecutorLogicError(
                message=f"Step '{step_dto.step_id}' thiếu trường 'scope' bắt buộc.",
                error_code="SCOPE_NOT_FOUND",
            )

        instance = self.registry.get(scope)
        self.active_hwnd = instance.hwnd
        self.active_pid = instance.pid

        # Kiểm tra tính sống còn và hiển thị của HWND (Self-Healing Scope)
        import win32gui

        is_alive = bool(
            self.active_hwnd
            and self.active_hwnd > 0
            and win32gui.IsWindow(self.active_hwnd)
            and win32gui.IsWindowVisible(self.active_hwnd)
        )

        if not is_alive and self.active_pid and self.active_pid > 0:
            logger.warning(
                f"⚠️ HWND {self.active_hwnd} của Scope '{scope}' không còn tồn tại hoặc đã bị ẩn. "
                f"Đang kích hoạt Self-Healing để tìm cửa sổ chính của PID {self.active_pid}..."
            )
            healed_hwnd = OSProbes.find_window_by_criteria(
                pid=self.active_pid,
                visible_only=True,
                min_width=300,
                min_height=200,
                require_title=True,
            )
            if healed_hwnd:
                logger.info(
                    f"✅ Self-Healing thành công: Gán lại Scope '{scope}' từ HWND {self.active_hwnd} -> {healed_hwnd}"
                )
                self.active_hwnd = healed_hwnd
                instance.hwnd = healed_hwnd
                win_info = OSProbes.get_window_info(healed_hwnd)
                instance.title = win_info.get("title", instance.title)
                self.registry.unregister(scope)
                self.registry.register(scope, instance, entity_id=healed_hwnd)

        if self.active_hwnd and self.active_hwnd > 0:
            OSProbes.bring_window_to_front(self.active_hwnd)

    def bring_scope_to_front(self, scope: str) -> bool:
        """Đưa cửa sổ của một Desktop Scope lên foreground."""
        instance = self.registry.get_or_none(scope)
        if instance and instance.hwnd and instance.hwnd > 0:
            self.active_hwnd = instance.hwnd
            self.active_pid = instance.pid
            return OSProbes.bring_window_to_front(instance.hwnd)
        return False

    # ================================================================
    # ROUTING
    # ================================================================

    async def _route_step(self, step_dto: ExecutableStepDTO) -> Any:
        step_obj = step_dto.step if hasattr(step_dto, "step") else step_dto
        match step_obj.type:
            case "app_launch":
                return await self._handle_app_launch(step_dto)
            case "wait_for_window":
                return await self._handle_wait_for_window(step_dto)
            case "app_click":
                return await self._handle_app_click(step_dto)
            case "app_hover":
                return await self._handle_app_hover(step_dto)
            case "app_fill":
                return await self._handle_app_fill(step_dto)
            case "app_clear":
                return await self._handle_app_clear(step_dto)
            case "app_keypress":
                return await self._handle_app_keypress(step_dto)
            case "app_wait_for_element":
                return await self._handle_app_wait_for_element(step_dto)
            case "app_extract":
                return await self._handle_app_extract(step_dto)
            case _:
                raise NotImplementedError(
                    f"DesktopExecutor chưa hỗ trợ step type: '{step_obj.type}'"
                )

    # ================================================================
    # APPLICATION LIFECYCLE & WINDOW MANAGEMENT
    # ================================================================

    async def _handle_app_launch(self, step_dto: ExecutableStepDTO) -> None:
        """
        Khởi động ứng dụng Desktop theo cấu hình AppLaunchConfig và gán vào assign_scope.
        """
        step: AppLaunchStep = step_dto.step  # type: ignore
        assign_scope = (
            step_dto.assign_scope
            or getattr(step, "assign_scope", None)
            or getattr(step, "scope", None)
        )
        if not assign_scope:
            raise ExecutorLogicError(
                message="AppLaunchStep bắt buộc phải khai báo 'assign_scope'.",
                error_code="SCOPE_NOT_FOUND",
            )

        launch_config: AppLaunchConfig | None = getattr(
            step_dto, "resolved_launch_config", None
        )
        if not launch_config:
            raise ExecutorLogicError(
                message="AppLaunchStep thiếu cấu hình resolved_launch_config từ Compiler.",
                error_code="APP_LAUNCH_FAILED",
            )

        cmd = list(launch_config.command)
        if launch_config.args:
            cmd.extend(launch_config.args)
        if not cmd:
            raise ExecutorLogicError(
                message="Lệnh thực thi command trong AppLaunchConfig rỗng.",
                error_code="APP_LAUNCH_FAILED",
            )

        cwd = str(launch_config.working_dir) if launch_config.working_dir else None
        env = os.environ.copy()
        if launch_config.env:
            env.update(launch_config.env)

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=cwd,
                env=env,
                shell=False,
            )
            self._spawned_processes.append(proc)
            logger.info(
                f"🚀 Đã khởi động ứng dụng Desktop (PID: {proc.pid}) cho Scope '{assign_scope}': {cmd}"
            )
        except FileNotFoundError as e:
            raise ExecutorLogicError(
                message=f"Không tìm thấy file thực thi: {cmd[0]} ({e})",
                error_code="APP_NOT_FOUND",
            )
        except Exception as e:
            raise ExecutorLogicError(
                message=f"Khởi động tiến trình thất bại: {e}",
                error_code="APP_LAUNCH_FAILED",
            )

        # Chờ Input Idle
        OSProbes.wait_for_input_idle(proc.pid, timeout_ms=5000)

        # Tìm HWND chính
        hwnd = 0
        if launch_config.startup_probe:
            probe = launch_config.startup_probe
            hwnd = await self._run_startup_probe(probe, proc.pid)
        else:
            # Polling ngắn 3s tìm top-level window của tiến trình vừa spawn
            excluded_hwnds = {
                eid
                for eid in self.registry.all_assigned_entity_ids()
                if isinstance(eid, int)
            }
            start_poll = time.time()
            while time.time() - start_poll < 3.0:
                candidate = OSProbes.find_window_by_criteria(
                    pid=proc.pid,
                    excluded_hwnds=excluded_hwnds,
                    min_width=300,
                    min_height=200,
                    require_title=True,
                )
                if candidate:
                    hwnd = candidate
                    break
                await asyncio.sleep(0.3)

        # Kiểm tra trạng thái window nếu tìm thấy
        win_title = None
        if hwnd > 0:
            if OSProbes.is_hung_app_window(hwnd):
                raise ExecutorLogicError(
                    message=f"Cửa sổ ứng dụng (HWND: {hwnd}) bị đơ/không phản hồi (IsHungAppWindow).",
                    error_code="APP_HUNG",
                )
            OSProbes.bring_window_to_front(hwnd)
            win_info = OSProbes.get_window_info(hwnd)
            win_title = win_info.get("title")

            # Thực thi Post-start Hook nếu có
            if launch_config.lifecycle and launch_config.lifecycle.post_start:
                await self._run_lifecycle_hook(
                    launch_config.lifecycle.post_start, hwnd
                )

        # Đăng ký vào BijectiveRegistry
        entity_id = hwnd if hwnd > 0 else proc.pid
        instance = DesktopInstance(
            scope=assign_scope,
            hwnd=hwnd,
            pid=win_info.get("pid", proc.pid) if hwnd > 0 else proc.pid,
            process_name=cmd[0],
            title=win_title,
            proc=proc,
        )
        self.registry.register(assign_scope, instance, entity_id=entity_id)

    async def _handle_wait_for_window(self, step_dto: ExecutableStepDTO) -> None:
        """
        Chờ xuất hiện cửa sổ mới (ví dụ Dialog, Sub-window, hoặc App con được spawn)
        và gán vào assign_scope.
        Áp dụng Unbound Entity Filter để loại trừ toàn bộ các HWND đã gán trước đó.
        """
        step: WaitForWindowStep = step_dto.step  # type: ignore
        assign_scope = step.assign_scope
        filter_pid: int | None = None

        if step.scope:
            parent_instance = self.registry.get(step.scope)
            filter_pid = parent_instance.pid

        excluded_hwnds = {
            eid
            for eid in self.registry.all_assigned_entity_ids()
            if isinstance(eid, int)
        }

        timeout_s = step.timeout_ms / 1000.0
        start_time = time.time()
        found_hwnd: int | None = None

        while time.time() - start_time < timeout_s:
            candidate = OSProbes.find_window_by_criteria(
                title_pattern=step.title_pattern,
                pid=filter_pid,
                excluded_hwnds=excluded_hwnds,
                min_width=200,
                min_height=150,
                require_title=True,
            )
            if candidate:
                found_hwnd = candidate
                break
            await asyncio.sleep(0.3)

        if not found_hwnd:
            raise ExecutorLogicError(
                message=(
                    f"Hết thời gian chờ {step.timeout_ms}ms cho cửa sổ mới khớp pattern "
                    f"'{step.title_pattern}' (Scope cha: {step.scope or 'toàn hệ thống'})."
                ),
                error_code="WINDOW_NOT_FOUND",
            )

        if OSProbes.is_hung_app_window(found_hwnd):
            raise ExecutorLogicError(
                message=f"Cửa sổ mới (HWND: {found_hwnd}) đang bị đơ/không phản hồi.",
                error_code="APP_HUNG",
            )

        # Auto-focus cửa sổ mới lên trước
        OSProbes.bring_window_to_front(found_hwnd)
        win_info = OSProbes.get_window_info(found_hwnd)

        instance = DesktopInstance(
            scope=assign_scope,
            hwnd=found_hwnd,
            pid=win_info.get("pid", filter_pid or 0),
            title=win_info.get("title"),
        )
        if self.registry.has(assign_scope):
            self.registry.unregister(assign_scope)
        self.registry.register(assign_scope, instance, entity_id=found_hwnd)
        logger.info(
            f"🪟 Gán thành công cửa sổ mới HWND {found_hwnd} ('{win_info.get('title')}') vào Scope '{assign_scope}'"
        )

    async def _run_startup_probe(self, probe: Any, pid: int) -> int:
        """Thực hiện thăm dò StartupProbe và trả về HWND cửa sổ chính."""
        if probe.initial_delay_seconds > 0:
            await asyncio.sleep(probe.initial_delay_seconds)

        excluded_hwnds = {
            eid
            for eid in self.registry.all_assigned_entity_ids()
            if isinstance(eid, int)
        }

        start_time = time.time()
        while time.time() - start_time < probe.timeout_seconds:
            is_proc_alive = OSProbes.is_process_running(pid)
            probe_pid = pid if is_proc_alive else None

            # Yêu cầu kích thước tối thiểu và có tiêu đề để loại trừ Splash Screen & các helper widgets phụ trợ
            hwnd = OSProbes.find_window_by_criteria(
                title_pattern=probe.window_title_pattern,
                process_name=probe.process_name,
                pid=probe_pid,
                excluded_hwnds=excluded_hwnds,
                min_width=300,
                min_height=200,
                require_title=True,
            )
            if hwnd:
                if OSProbes.is_hung_app_window(hwnd):
                    raise ExecutorLogicError(
                        message=f"Cửa sổ ứng dụng (HWND: {hwnd}) bị đơ/không phản hồi (IsHungAppWindow).",
                        error_code="APP_HUNG",
                    )
                logger.info(
                    f"✅ Startup Probe thành công: Tìm thấy cửa sổ chính HWND {hwnd}"
                )
                return hwnd

            if not is_proc_alive:
                # Nếu launcher shim (như calc.exe) đã exit nhưng có khai báo window_title_pattern hoặc process_name,
                # tiếp tục chờ cửa sổ xuất hiện thay vì ngắt sớm
                if not (probe.process_name or probe.window_title_pattern):
                    raise ExecutorLogicError(
                        message=f"Tiến trình (PID: {pid}) bị sập đột ngột trong giai đoạn khởi động.",
                        error_code="APP_CRASHED",
                    )

            await asyncio.sleep(probe.period_seconds)

        raise ExecutorLogicError(
            message=f"Startup probe hết thời gian chờ sau {probe.timeout_seconds}s.",
            error_code="TIMEOUT",
        )

    async def _run_lifecycle_hook(self, hook: Any, hwnd: int) -> None:
        """Thực thi action trong lifecycle hook (maximize, bring_to_front...)."""
        if hwnd > 0:
            if hook.action == "maximize":
                import ctypes

                ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            elif hook.action == "bring_to_front":
                OSProbes.bring_window_to_front(hwnd)
        if hook.action == "send_keys" and hook.keys:
            import pywinauto.keyboard as keyboard

            for key in hook.keys:
                keyboard.send_keys(key)

    # ================================================================
    # UI INTERACTIONS (Mouse & Keyboard trên con trỏ self.active_hwnd)
    # ================================================================

    def _resolve_element(self, step_dto: ExecutableStepDTO) -> ResolvedDesktopElement:
        target: AppTarget | None = getattr(step_dto, "resolved_target", None)
        if not target:
            raise ExecutorLogicError(
                message=f"Step '{step_dto.step_id}' thiếu resolved_target.",
                error_code="ELEMENT_NOT_FOUND",
            )
        return self.resolver.resolve(target, hwnd=self.active_hwnd)

    async def _handle_app_click(self, step_dto: ExecutableStepDTO) -> None:
        step: AppClickStep = step_dto.step  # type: ignore
        element = self._resolve_element(step_dto)
        element.click(button=step.button, double=(step.button == "double"))

    async def _handle_app_hover(self, step_dto: ExecutableStepDTO) -> None:
        element = self._resolve_element(step_dto)
        element.hover()

    async def _handle_app_fill(self, step_dto: ExecutableStepDTO) -> None:
        step: AppFillStep = step_dto.step  # type: ignore
        element = self._resolve_element(step_dto)
        element.fill(
            value=step.input_value,
            clear_first=step.clear_first,
            typing_delay_ms=step.typing_delay_ms,
        )

    async def _handle_app_clear(self, step_dto: ExecutableStepDTO) -> None:
        element = self._resolve_element(step_dto)
        element.clear()

    async def _handle_app_keypress(self, step_dto: ExecutableStepDTO) -> None:
        step: AppKeyPressStep = step_dto.step  # type: ignore
        if getattr(step_dto, "resolved_target", None):
            element = self._resolve_element(step_dto)
            element.click()

        import pywinauto.keyboard as keyboard

        for key in step.keys:
            keyboard.send_keys(key, with_spaces=True)
            if step.delay_between_keys_ms > 0:
                await asyncio.sleep(step.delay_between_keys_ms / 1000.0)

    async def _handle_app_wait_for_element(self, step_dto: ExecutableStepDTO) -> None:
        step: AppWaitForElementStep = step_dto.step  # type: ignore
        element = self._resolve_element(step_dto)
        found = element.wait_for(
            state=step.state, timeout_s=step.timeout_ms / 1000.0
        )
        if not found:
            raise ExecutorLogicError(
                message=f"Hết thời gian chờ {step.timeout_ms}ms cho phần tử đạt trạng thái '{step.state}'",
                error_code="TIMEOUT",
            )

    async def _handle_app_extract(self, step_dto: ExecutableStepDTO) -> Any:
        step: AppExtractStep = step_dto.step  # type: ignore
        element = self._resolve_element(step_dto)
        val = element.get_attribute(step.extract_target)
        if val is None:
            raise ExecutorLogicError(
                message=f"Không trích xuất được thuộc tính '{step.extract_target}' từ phần tử.",
                error_code="EXTRACT_FAILED",
            )
        return val
