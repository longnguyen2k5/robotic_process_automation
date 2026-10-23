import asyncio
import time
from pathlib import Path

from PIL import ImageGrab

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppUIStepBase,
)
from backend.app.domains.compiler.domain.schemas.steps.common.common_steps import (
    SleepStep,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_steps import (
    WebUIStepBase,
)
from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)
from backend.app.domains.execution.application.interfaces.base_executor import (
    BaseExecutor,
)
from backend.app.domains.execution.application.interfaces.base_vision_engine import (
    BaseVisionEngine,
)
from backend.app.domains.execution.domain.exceptions import (
    ErrorMapper,
    ExecutorLogicError,
)
from backend.app.domains.execution.infrastructure.recording.desktop_screen_recorder import (
    DesktopScreenRecorder,
)

import logging

logger = logging.getLogger("StepOrchestrator")

_WEB_NAVIGATION_TYPES = frozenset({
    "goto", "goback", "wait_for_url",
    "wait_for_tab", "attach_web", "key_press",
    "extract_state", "dialog", "interceptor",
})

_APP_LIFECYCLE_TYPES = frozenset({
    "app_launch", "wait_for_window", "app_keypress",
})

_COMMON_TYPES = frozenset({
    "sleep", "clipboard",
})


class StepOrchestrator:
    """
    Hộp đen điều phối thực thi của Execution Domain.

    - Đầu vào: ExecutableStepDTO (từ Compiler)
    - Đầu ra: ExecutorResultDTO (kết quả thuần túy)
    - Nhiệm vụ:
      1. Quản lý Global Scope Namespace duy nhất (_scope_to_domain).
      2. Chặn trùng lặp alias giữa các domain (SCOPE_ALREADY_EXISTS).
      3. Chặn dùng nhầm scope của domain khác (SCOPE_DOMAIN_MISMATCH).
      4. Định tuyến step đến đúng Worker Executor, bọc lỗi qua ErrorMapper.
      5. Thu hồi tài nguyên theo Blueprint Session (cleanup_session).
      6. Điều khiển quay màn hình desktop độc lập phục vụ audit / video recording.
    """

    def __init__(
        self,
        web_executor: BaseExecutor | None = None,
        desktop_executor: BaseExecutor | None = None,
        java_executor: BaseExecutor | None = None,
        vision_engine: BaseVisionEngine | None = None,
        screen_recorder: DesktopScreenRecorder | None = None,
    ):
        self._web_executor = web_executor
        self._desktop_executor = desktop_executor
        self._java_executor = java_executor
        self._vision_engine = vision_engine
        self._screen_recorder = screen_recorder or DesktopScreenRecorder()
        self._scope_to_domain: dict[str, str] = {}
        self._web_scope_to_browser_scope: dict[str, str] = {}

    # ========================================
    # PUBLIC: Thực thi Step
    # ========================================

    async def execute_step(self, executable_step: ExecutableStepDTO) -> ExecutorResultDTO:
        """
        Nhận ExecutableStepDTO → Kiểm tra Scope Namespace → Định tuyến → Thực thi vật lý → Trả ExecutorResultDTO.
        Mọi exception từ Worker đều được bắt và ánh xạ thành error_code chuẩn hóa.
        """
        start_time = time.perf_counter()

        # 1. Xử lý các step Universal (không cần Executor)
        step_type = executable_step.type
        step = executable_step.step

        if step_type == "sleep":
            return await self._handle_sleep(executable_step, start_time)

        if step_type == "clipboard":
            return await self._handle_clipboard(executable_step, start_time)

        # 2. Xác định Domain & Executor tương ứng
        domain = self._resolve_step_domain(executable_step)
        executor = self._resolve_executor(executable_step)
        if executor is None:
            return ExecutorResultDTO(
                status="FAILED",
                duration_ms=self._elapsed_ms(start_time),
                error_code="NO_EXECUTOR_FOUND",
                error_message=f"Không tìm thấy executor phù hợp cho step type '{step_type}'",
            )

        # 3. Quản lý & Xác thực Global Scope Namespace
        assign_scope = (
            getattr(executable_step, "assign_scope", None)
            or getattr(step, "assign_scope", None)
        )
        step_scope = (
            getattr(executable_step, "scope", None)
            or getattr(step, "scope", None)
        )

        try:
            # 3.1. Xử lý liên kết Web Scope ↔ Browser Desktop Scope cho attach_web
            if step_type == "attach_web":
                browser_scope = step_scope
                if not browser_scope and self._desktop_executor and hasattr(self._desktop_executor, "registry"):
                    for d_scope in self._desktop_executor.registry.all_assigned_scopes():
                        inst = self._desktop_executor.registry.get_or_none(d_scope)
                        if inst and inst.process_name and any(b in inst.process_name.lower() for b in ("chrome", "msedge", "brave", "browser")):
                            browser_scope = d_scope
                            break
                    if not browser_scope:
                        for d_scope in self._desktop_executor.registry.all_assigned_scopes():
                            if any(b in d_scope.lower() for b in ("chrome", "browser", "web")):
                                browser_scope = d_scope
                                break
                if assign_scope and browser_scope:
                    self._web_scope_to_browser_scope[assign_scope] = browser_scope
                # Tránh nhầm browser_scope là scope thực thi của step web
                step_scope = None

            if assign_scope:
                if assign_scope in self._scope_to_domain:
                    existing_domain = self._scope_to_domain[assign_scope]
                    if existing_domain == domain and step_type in ("wait_for_window", "app_launch"):
                        # Cho phép tái sử dụng/gán lại scope trong cùng domain khi action retry hoặc re-open window
                        if self._desktop_executor and hasattr(self._desktop_executor, "registry"):
                            self._desktop_executor.registry.unregister(assign_scope)
                    else:
                        raise ExecutorLogicError(
                            message=f"Scope alias '{assign_scope}' đã tồn tại trong hệ thống (thuộc domain '{existing_domain}').",
                            error_code="SCOPE_ALREADY_EXISTS",
                        )

            if step_scope:
                if step_scope in self._scope_to_domain:
                    existing_domain = self._scope_to_domain[step_scope]
                    if domain and existing_domain != domain:
                        raise ExecutorLogicError(
                            message=(
                                f"Scope '{step_scope}' thuộc domain '{existing_domain}', "
                                f"không thể sử dụng cho step thuộc domain '{domain}'."
                            ),
                            error_code="SCOPE_DOMAIN_MISMATCH",
                        )
                elif domain:
                    # Ghi nhận domain cho scope nếu chưa có (hỗ trợ step khởi đầu trực tiếp)
                    self._scope_to_domain[step_scope] = domain

            # 3.2. Đảm bảo cửa sổ trình duyệt chứa Web Scope được đưa lên Foreground trước khi thực thi
            if domain == "web" and self._desktop_executor and hasattr(self._desktop_executor, "bring_scope_to_front"):
                target_web_scope = step_scope or assign_scope
                if target_web_scope:
                    b_scope = self._web_scope_to_browser_scope.get(target_web_scope)
                    if not b_scope and self._desktop_executor and hasattr(self._desktop_executor, "registry"):
                        # Fallback nếu chưa lưu: lấy browser desktop scope đầu tiên
                        for d_scope in self._desktop_executor.registry.all_assigned_scopes():
                            if any(b in d_scope.lower() for b in ("chrome", "browser")):
                                b_scope = d_scope
                                self._web_scope_to_browser_scope[target_web_scope] = d_scope
                                break
                    if b_scope:
                        self._desktop_executor.bring_scope_to_front(b_scope)

            # 4. Giao việc cho Executor thực thi lệnh vật lý
            result = await executor.execute_step(executable_step)

            # Đăng ký thành công assign_scope vào global namespace
            if result.status == "SUCCESS" and assign_scope and domain:
                self._scope_to_domain[assign_scope] = domain

            # Đảm bảo duration_ms luôn được ghi nhận từ Orchestrator
            if result.duration_ms == 0.0:
                result.duration_ms = self._elapsed_ms(start_time)
            return result
        except Exception as e:
            err_code = ErrorMapper.get_error_code(e)
            return ExecutorResultDTO(
                status="FAILED",
                duration_ms=self._elapsed_ms(start_time),
                error_code=err_code,
                error_message=str(e),
            )

    async def cleanup_session(self) -> None:
        """
        Thu hồi toàn bộ tài nguyên (GC theo Blueprint Session).
        Đóng các ứng dụng/cửa sổ đã mở, kết nối trình duyệt, hủy recording dang dở, sau đó làm sạch namespace.
        """
        # Nếu recorder còn đang chạy (do unhandled crash hoặc timeout), an toàn discard
        if self._screen_recorder and self._screen_recorder.is_recording:
            try:
                self._screen_recorder.stop_and_discard()
            except Exception as e:
                logger.warning(f"Lỗi khi hủy video recording trong cleanup: {e}")

        if self._desktop_executor and hasattr(self._desktop_executor, "cleanup_session"):
            try:
                res = self._desktop_executor.cleanup_session()
                if asyncio.iscoroutine(res):
                    await res
            except Exception as e:
                logger.warning(f"Lỗi khi dọn dẹp desktop executor: {e}")

        if self._web_executor and hasattr(self._web_executor, "cleanup_session"):
            try:
                res = self._web_executor.cleanup_session()
                if asyncio.iscoroutine(res):
                    await res
            except Exception as e:
                logger.warning(f"Lỗi khi dọn dẹp web executor: {e}")

        self._scope_to_domain.clear()
        self._web_scope_to_browser_scope.clear()

    # ========================================
    # PUBLIC: Helper cho Runner (Không phải step)
    # ========================================

    @property
    def is_recording(self) -> bool:
        """Kiểm tra xem màn hình desktop có đang được quay video hay không."""
        return self._screen_recorder.is_recording

    def start_recording(self, output_path: str | Path, fps: int = 10) -> None:
        """
        Bắt đầu quay video toàn màn hình desktop.
        Được Runner kích hoạt ở đầu Action nếu cấu hình record_video bật.
        """
        self._screen_recorder.start(output_path=output_path, fps=fps)

    def stop_recording(self, save: bool = True) -> Path | None:
        """
        Dừng quay video desktop.
        - save=True: Biên dịch và lưu file video/animation hoàn chỉnh, trả về Path.
        - save=False: Hủy bỏ video và xóa sạch file tạm.
        """
        if not self._screen_recorder.is_recording:
            return None
        if save:
            return self._screen_recorder.stop_and_save()
        else:
            self._screen_recorder.stop_and_discard()
            return None

    async def capture_screenshot(self, output_path: str | Path) -> Path:
        """
        Chụp ảnh toàn màn hình desktop hiện tại.
        Được Runner gọi khi cần audit (lỗi, chính sách screenshot_level).
        Trả về Path file ảnh PNG đã lưu.
        """
        dest = Path(output_path).resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            screenshot = ImageGrab.grab(all_screens=True)
        except Exception:
            screenshot = ImageGrab.grab()
        screenshot.save(dest, format="PNG")
        return dest

    # ========================================
    # PRIVATE: Xử lý step Universal
    # ========================================

    async def _handle_sleep(
        self, executable_step: ExecutableStepDTO, start_time: float
    ) -> ExecutorResultDTO:
        """Xử lý SleepStep: dừng chờ timeout_ms milliseconds."""
        step = executable_step.step
        if isinstance(step, SleepStep):
            duration_s = step.timeout_ms / 1000.0
        else:
            duration_s = getattr(step, "timeout_ms", 0) / 1000.0
        await asyncio.sleep(duration_s)
        return ExecutorResultDTO(
            status="SUCCESS",
            duration_ms=self._elapsed_ms(start_time),
        )

    async def _handle_clipboard(
        self, executable_step: ExecutableStepDTO, start_time: float
    ) -> ExecutorResultDTO:
        """Xử lý ClipboardStep: đọc/ghi clipboard hệ điều hành."""
        step = executable_step.step
        mode = getattr(step, "mode", "read")

        try:
            import pyperclip  # type: ignore[import-untyped]

            if mode == "write":
                text = getattr(step, "text_value", "") or ""
                pyperclip.copy(text)
                return ExecutorResultDTO(
                    status="SUCCESS",
                    duration_ms=self._elapsed_ms(start_time),
                )
            else:
                content = pyperclip.paste()
                return ExecutorResultDTO(
                    status="SUCCESS",
                    duration_ms=self._elapsed_ms(start_time),
                    extracted_data=content,
                )
        except Exception as e:
            return ExecutorResultDTO(
                status="FAILED",
                duration_ms=self._elapsed_ms(start_time),
                error_code="CLIPBOARD_ERROR",
                error_message=str(e),
            )

    # ========================================
    # PRIVATE: Định tuyến Executor
    # ========================================

    def _resolve_executor(self, executable_step: ExecutableStepDTO) -> BaseExecutor | None:
        """
        Xác định Executor phù hợp dựa trên:
        1. Step type string (cho navigation/lifecycle steps)
        2. isinstance check (cho UI interaction steps kế thừa WebUIStepBase/AppUIStepBase)
        """
        step_type = executable_step.type
        step = executable_step.step

        # Web navigation & browser control steps
        if step_type in _WEB_NAVIGATION_TYPES:
            return self._web_executor

        # App lifecycle & window management steps
        if step_type in _APP_LIFECYCLE_TYPES:
            return self._desktop_executor

        # Web UI interaction steps (click, fill, hover, extract... trên Web)
        if isinstance(step, WebUIStepBase):
            return self._web_executor

        # App UI interaction steps (click, fill, hover... trên Desktop)
        if isinstance(step, AppUIStepBase):
            return self._desktop_executor

        # Java steps (fallback kiểm tra attribute engine)
        if hasattr(step, "engine") and getattr(step, "engine") == "java":
            return self._java_executor

        return None

    def _resolve_step_domain(self, executable_step: ExecutableStepDTO) -> str | None:
        """Xác định Domain của step (web, desktop, java)."""
        step_type = executable_step.type
        step = executable_step.step

        if step_type in _WEB_NAVIGATION_TYPES or isinstance(step, WebUIStepBase):
            return "web"

        if step_type in _APP_LIFECYCLE_TYPES or isinstance(step, AppUIStepBase):
            return "desktop"

        if hasattr(step, "engine") and getattr(step, "engine") == "java":
            return "java"

        return None

    # ========================================
    # PRIVATE: Utility
    # ========================================

    @staticmethod
    def _elapsed_ms(start_time: float) -> float:
        """Tính thời gian đã trôi qua từ start_time (milliseconds)."""
        return (time.perf_counter() - start_time) * 1000.0
