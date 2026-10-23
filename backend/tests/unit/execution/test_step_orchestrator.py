import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.domain.schemas.steps.common.common_steps import (
    SleepStep,
    ClipboardStep,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_steps import (
    GotoStep,
    ClickStep,
    WaitForTabStep,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppLaunchStep,
    AppClickStep,
)
from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)
from backend.app.domains.execution.application.services.step_orchestrator import (
    StepOrchestrator,
)
from backend.app.domains.execution.domain.exceptions import ExecutorLogicError


# ========================================
# Fixtures
# ========================================


def _make_executable(step) -> ExecutableStepDTO:
    """Helper tạo ExecutableStepDTO từ step schema."""
    return ExecutableStepDTO(step=step)


def _make_orchestrator(
    web_executor=None, desktop_executor=None, java_executor=None
) -> StepOrchestrator:
    """Helper tạo StepOrchestrator với mock executors."""
    return StepOrchestrator(
        web_executor=web_executor,
        desktop_executor=desktop_executor,
        java_executor=java_executor,
    )


def _make_mock_executor(result: ExecutorResultDTO | None = None) -> AsyncMock:
    """Helper tạo mock executor trả về kết quả mong muốn."""
    mock = AsyncMock()
    if result is None:
        result = ExecutorResultDTO(status="SUCCESS", duration_ms=10.0)
    mock.execute_step.return_value = result
    return mock


# ========================================
# Test: Routing - Web Steps
# ========================================


class TestStepOrchestratorWebRouting:
    @pytest.mark.asyncio
    async def test_route_goto_step_to_web_executor(self):
        web_exec = _make_mock_executor()
        orch = _make_orchestrator(web_executor=web_exec)

        step = GotoStep(step_id="s1", scope="web_main", target_url="https://example.com")
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        web_exec.execute_step.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_route_web_ui_step_to_web_executor(self):
        web_exec = _make_mock_executor()
        orch = _make_orchestrator(web_executor=web_exec)

        step = ClickStep(
            step_id="s2",
            scope="web_main",
            target="domains/pizza/inventory/targets/BTN_SUBMIT",
        )
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        web_exec.execute_step.assert_awaited_once()


# ========================================
# Test: Routing - Desktop Steps
# ========================================


class TestStepOrchestratorDesktopRouting:
    @pytest.mark.asyncio
    async def test_route_app_launch_to_desktop_executor(self):
        desktop_exec = _make_mock_executor()
        orch = _make_orchestrator(desktop_executor=desktop_exec)

        step = AppLaunchStep(
            step_id="s3",
            assign_scope="app_main",
            launch_config="domains/sap/launch_configs/SAP_LOGON",
        )
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        desktop_exec.execute_step.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_route_app_ui_step_to_desktop_executor(self):
        desktop_exec = _make_mock_executor()
        orch = _make_orchestrator(desktop_executor=desktop_exec)

        step = AppClickStep(
            step_id="s4",
            scope="app_main",
            target="domains/sap/targets/BTN_LOGIN",
        )
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        desktop_exec.execute_step.assert_awaited_once()


# ========================================
# Test: Routing - No Executor Found
# ========================================


class TestStepOrchestratorNoExecutor:
    @pytest.mark.asyncio
    async def test_returns_failed_when_no_executor_found(self):
        orch = _make_orchestrator()  # Không inject executor nào

        step = GotoStep(step_id="s5", scope="web_main", target_url="https://example.com")
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "FAILED"
        assert result.error_code == "NO_EXECUTOR_FOUND"
        assert "goto" in result.error_message


# ========================================
# Test: Universal Steps (sleep, clipboard)
# ========================================


class TestStepOrchestratorUniversalSteps:
    @pytest.mark.asyncio
    async def test_sleep_step_returns_success(self):
        orch = _make_orchestrator()

        step = SleepStep(step_id="s6", timeout_ms=50)
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        assert result.duration_ms >= 40  # Cho phép sai số nhỏ

    @pytest.mark.asyncio
    async def test_clipboard_write_step(self):
        orch = _make_orchestrator()

        step = ClipboardStep(step_id="s7", mode="write", text_value="hello clipboard")

        mock_pyperclip = MagicMock()
        with patch.dict("sys.modules", {"pyperclip": mock_pyperclip}):
            result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        mock_pyperclip.copy.assert_called_once_with("hello clipboard")

    @pytest.mark.asyncio
    async def test_clipboard_read_step(self):
        orch = _make_orchestrator()

        step = ClipboardStep(step_id="s8", mode="read")

        mock_pyperclip = MagicMock()
        mock_pyperclip.paste.return_value = "pasted data"
        with patch.dict("sys.modules", {"pyperclip": mock_pyperclip}):
            result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        assert result.extracted_data == "pasted data"


# ========================================
# Test: Error Handling qua ErrorMapper
# ========================================


class TestStepOrchestratorErrorHandling:
    @pytest.mark.asyncio
    async def test_executor_exception_mapped_to_error_code(self):
        web_exec = AsyncMock()
        web_exec.execute_step.side_effect = ExecutorLogicError(
            "Element hidden", error_code="ELEMENT_NOT_FOUND"
        )
        orch = _make_orchestrator(web_executor=web_exec)

        step = GotoStep(step_id="s9", scope="web_main", target_url="https://example.com")
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "FAILED"
        assert result.error_code == "ELEMENT_NOT_FOUND"
        assert "Element hidden" in result.error_message
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_generic_exception_mapped_to_unknown_error(self):
        web_exec = AsyncMock()
        web_exec.execute_step.side_effect = RuntimeError("Unexpected crash")
        orch = _make_orchestrator(web_executor=web_exec)

        step = GotoStep(step_id="s10", scope="web_main", target_url="https://example.com")
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "FAILED"
        assert result.error_code == "UNKNOWN_ERROR"
        assert "Unexpected crash" in result.error_message

    @pytest.mark.asyncio
    async def test_executor_result_duration_backfilled(self):
        """Nếu executor trả duration_ms=0, orchestrator sẽ backfill."""
        web_exec = _make_mock_executor(
            ExecutorResultDTO(status="SUCCESS", duration_ms=0.0)
        )
        orch = _make_orchestrator(web_executor=web_exec)

        step = GotoStep(step_id="s11", scope="web_main", target_url="https://example.com")
        result = await orch.execute_step(_make_executable(step))

        assert result.status == "SUCCESS"
        assert result.duration_ms > 0  # Backfilled by orchestrator


# ========================================
# Test: Global Scope Namespace & Domain Validation
# ========================================


class TestStepOrchestratorGlobalNamespace:
    @pytest.mark.asyncio
    async def test_duplicate_assign_scope_across_domains_fails(self):
        desktop_exec = _make_mock_executor()
        web_exec = _make_mock_executor()
        orch = _make_orchestrator(desktop_executor=desktop_exec, web_executor=web_exec)

        # 1. Desktop gán alias 'main_view'
        step1 = AppLaunchStep(
            step_id="s_app",
            assign_scope="main_view",
            launch_config="configs/app",
        )
        res1 = await orch.execute_step(_make_executable(step1))
        assert res1.status == "SUCCESS"

        # 2. Web cũng cố gán alias 'main_view'
        step2 = WaitForTabStep(
            step_id="s_tab",
            scope="web_parent",
            assign_scope="main_view",
            url_pattern="https://.*",
        )
        res2 = await orch.execute_step(_make_executable(step2))
        assert res2.status == "FAILED"
        assert res2.error_code == "SCOPE_ALREADY_EXISTS"
        assert "main_view" in res2.error_message
        assert "desktop" in res2.error_message

    @pytest.mark.asyncio
    async def test_scope_domain_mismatch_fails(self):
        desktop_exec = _make_mock_executor()
        web_exec = _make_mock_executor()
        orch = _make_orchestrator(desktop_executor=desktop_exec, web_executor=web_exec)

        # 1. Desktop gán alias 'pos_screen'
        step1 = AppLaunchStep(
            step_id="s_app",
            assign_scope="pos_screen",
            launch_config="configs/app",
        )
        res1 = await orch.execute_step(_make_executable(step1))
        assert res1.status == "SUCCESS"

        # 2. Web Step (ClickStep) gọi nhầm scope 'pos_screen'
        step2 = ClickStep(
            step_id="s_web_click",
            scope="pos_screen",
            target="domains/pizza/inventory/targets/BTN_SUBMIT",
        )
        res2 = await orch.execute_step(_make_executable(step2))
        assert res2.status == "FAILED"
        assert res2.error_code == "SCOPE_DOMAIN_MISMATCH"
        assert "pos_screen" in res2.error_message
        assert "desktop" in res2.error_message

    @pytest.mark.asyncio
    async def test_cleanup_session_resets_namespace(self):
        desktop_exec = AsyncMock()
        desktop_exec.execute_step.return_value = ExecutorResultDTO(status="SUCCESS")
        desktop_exec.cleanup_session = AsyncMock()

        orch = _make_orchestrator(desktop_executor=desktop_exec)

        step1 = AppLaunchStep(
            step_id="s_app",
            assign_scope="temp_app",
            launch_config="configs/app",
        )
        res1 = await orch.execute_step(_make_executable(step1))
        assert res1.status == "SUCCESS"
        assert "temp_app" in orch._scope_to_domain

        # Cleanup session
        await orch.cleanup_session()
        assert orch._scope_to_domain == {}
        desktop_exec.cleanup_session.assert_awaited_once()

        # Sau khi cleanup, có thể dùng lại alias 'temp_app' mà không bị trùng
        res2 = await orch.execute_step(_make_executable(step1))
        assert res2.status == "SUCCESS"


# ========================================
# Test: Video Recording Integration
# ========================================


class TestStepOrchestratorRecording:
    @pytest.mark.asyncio
    async def test_recording_lifecycle_save(self, tmp_path):
        mock_recorder = MagicMock()
        mock_recorder.is_recording = False
        target_path = tmp_path / "video.webm"

        orch = StepOrchestrator(screen_recorder=mock_recorder)
        assert not orch.is_recording

        # Start recording
        orch.start_recording(output_path=target_path, fps=15)
        mock_recorder.start.assert_called_once_with(output_path=target_path, fps=15)

        # Giả lập recorder đang chạy
        mock_recorder.is_recording = True
        assert orch.is_recording

        # Stop and save
        mock_recorder.stop_and_save.return_value = target_path
        res_path = orch.stop_recording(save=True)
        mock_recorder.stop_and_save.assert_called_once()
        assert res_path == target_path

    @pytest.mark.asyncio
    async def test_recording_lifecycle_discard(self, tmp_path):
        mock_recorder = MagicMock()
        mock_recorder.is_recording = True

        orch = StepOrchestrator(screen_recorder=mock_recorder)
        res_path = orch.stop_recording(save=False)

        mock_recorder.stop_and_discard.assert_called_once()
        assert res_path is None

    @pytest.mark.asyncio
    async def test_cleanup_session_safely_discards_active_recording(self):
        mock_recorder = MagicMock()
        mock_recorder.is_recording = True

        orch = StepOrchestrator(screen_recorder=mock_recorder)
        await orch.cleanup_session()

        mock_recorder.stop_and_discard.assert_called_once()

