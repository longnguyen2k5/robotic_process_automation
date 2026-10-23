import pytest
from unittest.mock import AsyncMock, MagicMock
from backend.app.domains.schedules.application.dtos.schedule_dtos import CreateScheduleRequest
from backend.app.domains.schedules.application.services.schedule_service import ScheduleService
from backend.app.domains.schedules.domain.exceptions import InvalidScheduleError, ScheduleNotFoundError
from backend.app.infrastructure.database.models import ScheduleModel


@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.create.side_effect = lambda m: m
    return repo


@pytest.fixture
def mock_gateway():
    gateway = MagicMock()
    gateway.create_schedule = AsyncMock(return_value="sched-test-id")
    gateway.pause_schedule = AsyncMock()
    gateway.unpause_schedule = AsyncMock()
    gateway.trigger_schedule = AsyncMock()
    gateway.delete_schedule = AsyncMock()
    gateway.describe_schedule = AsyncMock(return_value=None)
    return gateway


@pytest.mark.asyncio
async def test_create_schedule_cron_success(mock_repo, mock_gateway):
    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)
    req = CreateScheduleRequest(
        name="Daily NetBox Check",
        blueprint_id="blueprints/netbox_check",
        schedule_type="CRON",
        cron_expression="0 8 * * *",
        overlap_policy="BUFFER_ONE",
    )

    res = await service.create_schedule(req)

    assert res.name == "Daily NetBox Check"
    assert res.blueprint_id == "blueprints/netbox_check"
    assert res.schedule_type == "CRON"
    assert res.cron_expression == "0 8 * * *"
    assert res.overlap_policy == "BUFFER_ONE"
    assert res.is_active is True
    mock_gateway.create_schedule.assert_called_once()
    mock_repo.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_schedule_interval_success(mock_repo, mock_gateway):
    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)
    req = CreateScheduleRequest(
        name="Every 30 Minutes",
        blueprint_id="blueprints/netbox_check",
        schedule_type="INTERVAL",
        interval_seconds=1800,
        overlap_policy="SKIP",
    )

    res = await service.create_schedule(req)

    assert res.schedule_type == "INTERVAL"
    assert res.interval_seconds == 1800
    assert res.overlap_policy == "SKIP"


@pytest.mark.asyncio
async def test_create_schedule_empty_blueprint_raises(mock_repo, mock_gateway):
    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)
    req = CreateScheduleRequest(
        name="Invalid Schedule",
        blueprint_id="   ",
        schedule_type="CRON",
        cron_expression="0 8 * * *",
    )

    with pytest.raises(InvalidScheduleError):
        await service.create_schedule(req)


@pytest.mark.asyncio
async def test_toggle_active_pause_and_unpause(mock_repo, mock_gateway):
    sample_model = ScheduleModel(
        id="sched_1",
        name="Test Schedule",
        blueprint_id="bp_1",
        task_queue="rpa-task-queue",
        temporal_schedule_id="sched-temporal-1",
        schedule_type="CRON",
        cron_expression="0 8 * * *",
        overlap_policy="BUFFER_ONE",
        is_active=True,
    )
    mock_repo.get_by_id.return_value = sample_model
    mock_repo.update.side_effect = lambda m: m

    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)

    # 1. Pause
    paused_res = await service.toggle_active("sched_1", is_active=False)
    assert paused_res.is_active is False
    mock_gateway.pause_schedule.assert_called_once_with("sched-temporal-1", note="Tạm dừng bởi người dùng")

    # 2. Unpause
    unpaused_res = await service.toggle_active("sched_1", is_active=True)
    assert unpaused_res.is_active is True
    mock_gateway.unpause_schedule.assert_called_once_with("sched-temporal-1", note="Kích hoạt bởi người dùng")


@pytest.mark.asyncio
async def test_trigger_now_success(mock_repo, mock_gateway):
    sample_model = ScheduleModel(
        id="sched_1",
        name="Test Schedule",
        blueprint_id="bp_1",
        task_queue="rpa-task-queue",
        temporal_schedule_id="sched-temporal-1",
        schedule_type="CRON",
        cron_expression="0 8 * * *",
        overlap_policy="BUFFER_ONE",
        is_active=True,
    )
    mock_repo.get_by_id.return_value = sample_model
    mock_repo.update.side_effect = lambda m: m
    mock_gateway.trigger_schedule.return_value = "sched-temporal-1-run-123"

    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)
    res = await service.trigger_now("sched_1")

    assert res.schedule_id == "sched_1"
    assert res.temporal_schedule_id == "sched-temporal-1"
    assert res.workflow_id == "sched-temporal-1-run-123"
    mock_gateway.trigger_schedule.assert_called_once_with("sched-temporal-1")


@pytest.mark.asyncio
async def test_delete_schedule_success(mock_repo, mock_gateway):
    sample_model = ScheduleModel(
        id="sched_1",
        name="Test Schedule",
        blueprint_id="bp_1",
        task_queue="rpa-task-queue",
        temporal_schedule_id="sched-temporal-1",
        schedule_type="CRON",
        cron_expression="0 8 * * *",
        overlap_policy="BUFFER_ONE",
        is_active=True,
    )
    mock_repo.get_by_id.return_value = sample_model
    mock_repo.delete.return_value = True

    service = ScheduleService(repo=mock_repo, temporal_gateway=mock_gateway)
    deleted = await service.delete_schedule("sched_1")

    assert deleted is True
    mock_gateway.delete_schedule.assert_called_once_with("sched-temporal-1")
    mock_repo.delete.assert_called_once_with("sched_1")
