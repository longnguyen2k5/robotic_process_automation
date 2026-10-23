from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from temporalio.client import (
    Client,
    Schedule,
    ScheduleActionStartWorkflow,
    ScheduleCalendarSpec,
    ScheduleIntervalSpec,
    ScheduleOverlapPolicy,
    SchedulePolicy,
    ScheduleRange,
    ScheduleSpec,
    ScheduleState,
    ScheduleUpdate,
    ScheduleUpdateInput,
)

from backend.app.core import config
from backend.app.domains.runner.application.dtos.plan_run_input import PlanRunInput
from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import (
    BlueprintRunnerWorkflow,
)
from backend.app.domains.runner.infrastructure.client import get_temporal_client
from backend.app.domains.schedules.domain.exceptions import InvalidScheduleError

if TYPE_CHECKING:
    from temporalio.client import ScheduleDescription, ScheduleHandle

logger = logging.getLogger(__name__)


class TemporalScheduleGateway:
    """Gateway tích hợp tương tác với Temporal Native Schedules API."""

    def __init__(self, client: Client | None = None) -> None:
        self._client = client

    async def _get_client(self) -> Client:
        if self._client is None:
            self._client = await get_temporal_client()
        return self._client

    def _map_overlap_policy(self, policy_str: str) -> ScheduleOverlapPolicy:
        policy_upper = (policy_str or "BUFFER_ONE").upper()
        if policy_upper == "SKIP":
            return ScheduleOverlapPolicy.SKIP
        elif policy_upper == "CANCEL_OTHER":
            return ScheduleOverlapPolicy.CANCEL_OTHER
        return ScheduleOverlapPolicy.BUFFER_ONE

    def _build_schedule_spec(
        self,
        schedule_type: str,
        cron_expression: str | None = None,
        interval_seconds: int | None = None,
        one_off_target_time: datetime | None = None,
    ) -> ScheduleSpec:
        stype = (schedule_type or "CRON").upper()

        if stype == "CRON":
            if not cron_expression or not cron_expression.strip():
                raise InvalidScheduleError("Loại lịch trình CRON bắt buộc phải có biểu thức cron_expression.")
            return ScheduleSpec(cron_expressions=[cron_expression.strip()])

        elif stype == "INTERVAL":
            if not interval_seconds or interval_seconds < 10:
                raise InvalidScheduleError("Loại lịch trình INTERVAL yêu cầu interval_seconds >= 10 giây.")
            return ScheduleSpec(
                intervals=[ScheduleIntervalSpec(every=timedelta(seconds=interval_seconds))]
            )

        elif stype == "ONE_OFF":
            if not one_off_target_time:
                raise InvalidScheduleError("Loại lịch trình ONE_OFF bắt buộc phải có mốc thời gian one_off_target_time.")
            return ScheduleSpec(
                calendars=[
                    ScheduleCalendarSpec(
                        year=[ScheduleRange(one_off_target_time.year)],
                        month=[ScheduleRange(one_off_target_time.month)],
                        day_of_month=[ScheduleRange(one_off_target_time.day)],
                        hour=[ScheduleRange(one_off_target_time.hour)],
                        minute=[ScheduleRange(one_off_target_time.minute)],
                        second=[ScheduleRange(one_off_target_time.second)],
                    )
                ]
            )

        raise InvalidScheduleError(f"Loại lịch trình '{schedule_type}' không được hỗ trợ (chỉ chấp nhận CRON, INTERVAL, ONE_OFF).")

    async def create_schedule(
        self,
        temporal_schedule_id: str,
        blueprint_id: str,
        inputs: dict[str, Any],
        task_queue: str | None = None,
        schedule_type: str = "CRON",
        cron_expression: str | None = None,
        interval_seconds: int | None = None,
        one_off_target_time: datetime | None = None,
        overlap_policy: str = "BUFFER_ONE",
        is_active: bool = True,
        note: str = "",
        change_id: str | None = None,
        schedule_id: str | None = None,
        triggered_by: str | None = None,
        options_override: dict[str, Any] | None = None,
    ) -> str:
        client = await self._get_client()
        queue = task_queue or config.DEFAULT_TASK_QUEUE

        spec = self._build_schedule_spec(
            schedule_type=schedule_type,
            cron_expression=cron_expression,
            interval_seconds=interval_seconds,
            one_off_target_time=one_off_target_time,
        )

        inputs_payload = dict(inputs) if inputs else {}
        if options_override is not None:
            if hasattr(options_override, "model_dump"):
                inputs_payload["_options_override"] = options_override.model_dump()
            elif isinstance(options_override, dict):
                inputs_payload["_options_override"] = options_override

        plan_input = PlanRunInput(
            workflow_id=f"{temporal_schedule_id}-run",
            blueprint_id=blueprint_id,
            inputs=inputs_payload,
            run_name=f"Schedule: {note or temporal_schedule_id}",
            change_id=change_id,
            schedule_id=schedule_id,
            triggered_by=triggered_by or f"schedule:{temporal_schedule_id}",
        )

        action = ScheduleActionStartWorkflow(
            BlueprintRunnerWorkflow.run,
            plan_input,
            id=f"{temporal_schedule_id}-run",
            task_queue=queue,
            execution_timeout=timedelta(minutes=60),
        )

        overlap_enum = self._map_overlap_policy(overlap_policy)
        policy = SchedulePolicy(overlap=overlap_enum)
        state = ScheduleState(paused=not is_active, note=note or f"Schedule for {blueprint_id}")

        schedule = Schedule(
            action=action,
            spec=spec,
            policy=policy,
            state=state,
        )

        logger.info(
            f"📅 Đang tạo Temporal Schedule '{temporal_schedule_id}' trên queue '{queue}', type='{schedule_type}', overlap='{overlap_policy}'"
        )
        await client.create_schedule(id=temporal_schedule_id, schedule=schedule)
        return temporal_schedule_id

    async def pause_schedule(self, temporal_schedule_id: str, note: str = "Paused by user") -> None:
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)
        await handle.pause(note=note)
        logger.info(f"⏸️ Đã tạm dừng Schedule '{temporal_schedule_id}' trên Temporal.")

    async def unpause_schedule(self, temporal_schedule_id: str, note: str = "Resumed by user") -> None:
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)
        await handle.unpause(note=note)
        logger.info(f"▶️ Đã kích hoạt lại Schedule '{temporal_schedule_id}' trên Temporal.")

    async def update_schedule(
        self,
        temporal_schedule_id: str,
        schedule_type: str | None = None,
        cron_expression: str | None = None,
        interval_seconds: int | None = None,
        one_off_target_time: datetime | None = None,
        overlap_policy: str | None = None,
        is_active: bool | None = None,
    ) -> None:
        """Cập nhật spec (cron/interval), overlap policy hoặc trạng thái của Schedule trên Temporal."""
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)

        new_spec = None
        if schedule_type:
            new_spec = self._build_schedule_spec(
                schedule_type=schedule_type,
                cron_expression=cron_expression,
                interval_seconds=interval_seconds,
                one_off_target_time=one_off_target_time,
            )

        new_policy = None
        if overlap_policy:
            new_policy = SchedulePolicy(overlap=self._map_overlap_policy(overlap_policy))

        async def _updater(input_data: ScheduleUpdateInput) -> ScheduleUpdate:
            sched = input_data.description.schedule
            updated_spec = new_spec if new_spec is not None else sched.spec
            updated_policy = new_policy if new_policy is not None else sched.policy
            updated_state = sched.state
            if is_active is not None:
                updated_state = ScheduleState(paused=not is_active, note=sched.state.note)

            return ScheduleUpdate(
                schedule=Schedule(
                    action=sched.action,
                    spec=updated_spec,
                    policy=updated_policy,
                    state=updated_state,
                )
            )

        try:
            await handle.update(_updater)
            logger.info(f"🔄 Đã cập nhật thành công Temporal Schedule '{temporal_schedule_id}'.")
        except Exception as e:
            logger.warning(f"⚠️ Không thể cập nhật Schedule '{temporal_schedule_id}' trên Temporal: {e}")
            raise

    async def trigger_schedule(self, temporal_schedule_id: str) -> str | None:
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)
        await handle.trigger()
        logger.info(f"⚡ Đã kích hoạt chạy ngay lập tức Schedule '{temporal_schedule_id}'.")

        # Chờ tối đa 1.5s để Temporal Server sinh action và lấy workflow_id vừa chạy
        for _ in range(5):
            await asyncio.sleep(0.3)
            try:
                desc = await handle.describe()
                if desc and desc.info:
                    if desc.info.running_actions:
                        return desc.info.running_actions[-1].action.workflow_id
                    if desc.info.recent_actions:
                        return desc.info.recent_actions[-1].action.workflow_id
            except Exception:
                pass
        return None

    async def delete_schedule(self, temporal_schedule_id: str) -> None:
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)
        try:
            await handle.delete()
            logger.info(f"🗑️ Đã xóa Schedule '{temporal_schedule_id}' khỏi Temporal.")
        except Exception as e:
            logger.warning(f"⚠️ Không thể xóa Schedule '{temporal_schedule_id}' trên Temporal (có thể không tồn tại): {e}")

    async def describe_schedule(self, temporal_schedule_id: str) -> ScheduleDescription | None:
        client = await self._get_client()
        handle = client.get_schedule_handle(temporal_schedule_id)
        try:
            return await handle.describe()
        except Exception as e:
            logger.warning(f"⚠️ Không thể describe Schedule '{temporal_schedule_id}': {e}")
            return None

    async def get_workflow_status(self, workflow_id: str) -> str | None:
        """Lấy trạng thái thực thi hiện tại của một workflow từ Temporal."""
        try:
            client = await self._get_client()
            handle = client.get_workflow_handle(workflow_id)
            desc = await handle.describe()
            if desc and desc.status:
                name = desc.status.name
                if name == "COMPLETED":
                    return "SUCCESS"
                return name
        except Exception as e:
            logger.debug(f"Không thể lấy trạng thái workflow '{workflow_id}' từ Temporal: {e}")
        return None
