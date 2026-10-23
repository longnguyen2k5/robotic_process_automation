from pathlib import Path
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.domains.compiler.application.dtos.parsed_action import ParsedActionDTO
from backend.app.domains.compiler.application.dtos.parsed_step import ParsedStepDTO
from backend.app.domains.compiler.domain.schemas.action import ActionAssertion
from backend.app.domains.compiler.domain.schemas.blueprint import ExecutionOptions
from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)
from backend.app.domains.execution.application.services.step_orchestrator import (
    StepOrchestrator,
)
from backend.app.domains.runner.application.activities.action_activities import (
    ActionActivities,
)
from backend.app.domains.runner.application.dtos.step_result_dto import (
    StepResultDTO,
)
from backend.app.infrastructure.storage.base_storage import BaseStorageService


@pytest.fixture
def mock_storage():
    storage = MagicMock(spec=BaseStorageService)
    storage.upload_file = AsyncMock(return_value="https://storage/artifact.ext")
    return storage


@pytest.fixture
def mock_activity_info():
    with patch("backend.app.domains.runner.application.activities.action_activities.activity.info") as mock_info, \
         patch("backend.app.domains.runner.application.activities.action_activities.activity.logger"):
        info_obj = MagicMock()
        info_obj.workflow_id = "wf_123"
        info_obj.workflow_run_id = "run_456"
        mock_info.return_value = info_obj
        yield info_obj


@pytest.fixture
def mock_orchestrator():
    orch = MagicMock(spec=StepOrchestrator)
    orch.is_recording = False
    orch.start_recording = MagicMock()
    orch.stop_recording = MagicMock(return_value=None)
    orch.capture_screenshot = AsyncMock()
    orch.execute_step = AsyncMock(return_value=ExecutorResultDTO(status="SUCCESS", duration_ms=10.0))
    orch.cleanup_session = AsyncMock()
    return orch


@pytest.fixture
def dummy_action():
    return ParsedActionDTO(
        action_id="domains/pizza/actions/FILL_FORM",
        options=ExecutionOptions(record_video="none"),
    )


# ========================================
# Test Cases
# ========================================


@pytest.mark.asyncio
async def test_action_activities_success_execution(mock_storage, dummy_action, mock_activity_info, mock_orchestrator):
    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    result = await activities.execute_action_activity(
        action=dummy_action,
        global_context={},
    )

    assert result.status == "SUCCESS"
    assert result.error_type is None
    mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_video_recording_always(mock_storage, dummy_action, mock_activity_info, mock_orchestrator, tmp_path):
    dummy_action.options = ExecutionOptions(record_video="always")
    fake_video_file = tmp_path / "video.webm"
    fake_video_file.write_bytes(b"dummy video data")

    # Giả lập khi start_recording thì is_recording chuyển thành True
    def fake_start(*args, **kwargs):
        mock_orchestrator.is_recording = True

    mock_orchestrator.start_recording.side_effect = fake_start
    mock_orchestrator.stop_recording.return_value = fake_video_file
    mock_storage.upload_file.return_value = "https://storage/audit/video.webm"

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    result = await activities.execute_action_activity(
        action=dummy_action,
        global_context={},
    )

    assert result.status == "SUCCESS"
    mock_orchestrator.start_recording.assert_called_once()
    mock_orchestrator.stop_recording.assert_called_once_with(save=True)
    assert result.video_url == "https://storage/audit/video.webm"
    mock_storage.upload_file.assert_awaited_once()
    mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_video_recording_retain_on_failure_success(
    mock_storage, dummy_action, mock_activity_info, mock_orchestrator
):
    dummy_action.options = ExecutionOptions(record_video="retain-on-failure")

    def fake_start(*args, **kwargs):
        mock_orchestrator.is_recording = True

    mock_orchestrator.start_recording.side_effect = fake_start

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    result = await activities.execute_action_activity(
        action=dummy_action,
        global_context={},
    )

    assert result.status == "SUCCESS"
    # Success -> discard video (save=False)
    mock_orchestrator.stop_recording.assert_called_once_with(save=False)
    assert result.video_url is None
    mock_storage.upload_file.assert_not_called()
    mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_video_recording_retain_on_failure_failed(
    mock_storage, dummy_action, mock_activity_info, mock_orchestrator, tmp_path
):
    dummy_action.options = ExecutionOptions(record_video="retain-on-failure")
    fake_video_file = tmp_path / "failed_video.webm"
    fake_video_file.write_bytes(b"dummy video data")

    def fake_start(*args, **kwargs):
        mock_orchestrator.is_recording = True

    mock_orchestrator.start_recording.side_effect = fake_start
    mock_orchestrator.stop_recording.return_value = fake_video_file
    mock_storage.upload_file.return_value = "https://storage/audit/failed_video.webm"

    # Giả lập step thất bại
    step = ParsedStepDTO(
        step_order=1,
        step_id="step_fail",
        raw_step_dict={"click": {"selector": "#btn"}},
        is_commit=False,
    )
    dummy_action.steps = [step]

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    with patch.object(activities, "_process_parsed_step") as mock_exec_step:
        mock_exec_step.return_value = StepResultDTO(
            step_order=1,
            step_id="step_fail",
            status="FAILED",
            error_code="ELEMENT_NOT_FOUND",
            error_message="Button not found",
        )

        result = await activities.execute_action_activity(
            action=dummy_action,
            global_context={},
        )

        assert result.status == "FAILED"
        assert result.error_type == "SYSTEM"
        # Action thất bại -> Phải lưu video (save=True)
        mock_orchestrator.stop_recording.assert_called_once_with(save=True)
        assert result.video_url == "https://storage/audit/failed_video.webm"
        mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_cleanup_session_always_called(
    mock_storage, dummy_action, mock_activity_info, mock_orchestrator
):
    step = ParsedStepDTO(
        step_order=1,
        step_id="step_crash",
        raw_step_dict={"click": {"selector": "#btn"}},
        is_commit=False,
    )
    dummy_action.steps = [step]

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    # Ném unhandled exception
    with patch.object(activities, "_process_parsed_step", side_effect=RuntimeError("Fatal Crash")):
        result = await activities.execute_action_activity(
            action=dummy_action,
            global_context={},
        )

        assert result.status == "FAILED"
        assert result.error_type == "SYSTEM"
        assert result.error_code == "UNHANDLED_EXCEPTION"
        # Dọn dẹp session luôn được thực thi trong khối finally:
        mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_dry_run_skips_commit_and_subsequent_steps(
    mock_storage, mock_activity_info, mock_orchestrator
):
    step1 = ParsedStepDTO(
        step_order=1,
        step_id="step_fill",
        raw_step_dict={"fill": {"selector": "#name", "value": "Alice"}},
        is_commit=False,
    )
    step2 = ParsedStepDTO(
        step_order=2,
        step_id="step_submit",
        raw_step_dict={"click": {"selector": "#submit-btn"}},
        is_commit=True,
    )
    step3 = ParsedStepDTO(
        step_order=3,
        step_id="step_extract_banner",
        raw_step_dict={"extract": {"selector": "#banner"}},
        is_commit=False,
        assign_to="banner_text",
    )

    action = ParsedActionDTO(
        action_id="domains/pizza/actions/FILL_FORM",
        options=ExecutionOptions(dry_run=True, record_video="none"),
        steps=[step1, step2, step3],
        outputs=["banner_text"],
        mock_outputs={"banner_text": "Order Success Mocked"},
    )

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    with patch.object(activities, "_process_parsed_step") as mock_exec_step:
        mock_exec_step.side_effect = [
            StepResultDTO(step_order=1, step_id="step_fill", status="SUCCESS"),
            StepResultDTO(
                step_order=2,
                step_id="step_submit",
                status="SKIPPED",
                error_message="DRY-RUN tại điểm chốt sổ",
            ),
        ]

        result = await activities.execute_action_activity(
            action=action,
            global_context={},
        )

        assert result.status == "SUCCESS"
        assert len(result.step_results) == 3
        assert result.step_results[0].status == "SUCCESS"
        assert result.step_results[1].status == "SKIPPED"
        assert result.step_results[1].error_message == "DRY-RUN tại điểm chốt sổ"
        assert result.step_results[2].status == "SKIPPED"
        assert "DRY-RUN" in result.step_results[2].error_message
        assert result.outputs.get("banner_text") == "Order Success Mocked"
        mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_assertion_failure(
    mock_storage, dummy_action, mock_activity_info, mock_orchestrator
):
    dummy_action.assertions = [
        ActionAssertion(that=["inputs.valid == True"], fail_msg="Validation failed")
    ]

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    result = await activities.execute_action_activity(
        action=dummy_action,
        global_context={"inputs": {"valid": False}},
    )

    assert result.status == "FAILED"
    assert result.error_type == "BUSINESS"
    assert result.error_code == "ASSERTION_FAILED"
    assert "Validation failed" in result.error_message
    mock_orchestrator.cleanup_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_activities_screenshot_on_fail(
    mock_storage, dummy_action, mock_activity_info, mock_orchestrator
):
    dummy_action.options = ExecutionOptions(screenshot_level="on_fail", record_video="none")
    dummy_action.assertions = [
        ActionAssertion(that=["1 == 2"], fail_msg="Check failed")
    ]
    mock_storage.upload_file.return_value = "https://storage/screenshot.png"

    activities = ActionActivities(
        storage_service=mock_storage,
        orchestrator_factory=lambda: mock_orchestrator,
    )

    result = await activities.execute_action_activity(
        action=dummy_action,
        global_context={},
    )

    assert result.status == "FAILED"
    mock_orchestrator.capture_screenshot.assert_awaited_once()
    assert result.screenshot_url == "https://storage/screenshot.png"
