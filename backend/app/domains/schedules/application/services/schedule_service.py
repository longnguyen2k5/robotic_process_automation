from __future__ import annotations

import datetime
import logging
import uuid
from typing import TYPE_CHECKING

from backend.app.core import config
from backend.app.domains.schedules.application.dtos.schedule_dtos import (
    CreateScheduleRequest,
    ScheduleResponseDTO,
    ScheduleTriggerResultDTO,
    UpdateScheduleRequest,
)
from backend.app.domains.schedules.domain.exceptions import (
    InvalidScheduleError,
    ScheduleNotFoundError,
)
from backend.app.infrastructure.database.models import ScheduleModel

if TYPE_CHECKING:
    from backend.app.domains.compiler.application.blueprint_registry_service import (
        BlueprintRegistryService,
    )
    from backend.app.domains.schedules.domain.interfaces.schedule_repository_interface import (
        IScheduleRepository,
    )
    from backend.app.domains.schedules.infrastructure.temporal.temporal_schedule_gateway import (
        TemporalScheduleGateway,
    )

logger = logging.getLogger(__name__)


class ScheduleService:
    """Service điều phối nghiệp vụ Lịch trình hẹn giờ chạy Blueprint/Change.
    
    Tích hợp hai chiều giữa PostgreSQL (Metadata, tìm kiếm, liên kết Change)
    và Temporal Server (Động cơ lập lịch chuẩn xác phân tán).
    """

    def __init__(
        self,
        repo: IScheduleRepository,
        temporal_gateway: TemporalScheduleGateway,
        registry: BlueprintRegistryService | None = None,
    ) -> None:
        self.repo = repo
        self.temporal_gateway = temporal_gateway
        self.registry = registry

    def _determine_default_overlap_policy(self, blueprint_id: str) -> str:
        """Tự động suy diễn overlap_policy dựa vào sensitivity_level của Blueprint."""
        if not self.registry:
            return "BUFFER_ONE"

        try:
            blueprint = self.registry.get_parsed_blueprint(blueprint_id)
            if blueprint and hasattr(blueprint, "classification"):
                level = getattr(blueprint.classification, "sensitivity_level", "MEDIUM")
                if level == "LOW":
                    return "SKIP"
        except Exception as e:
            logger.warning(f"Không thể đọc sensitivity_level cho blueprint '{blueprint_id}': {e}")

        return "BUFFER_ONE"

    async def create_schedule(self, req: CreateScheduleRequest) -> ScheduleResponseDTO:
        """Tạo mới lịch trình trên Temporal Server và lưu bản ghi vào Database."""
        if not req.blueprint_id or not req.blueprint_id.strip():
            raise InvalidScheduleError("blueprint_id không được để trống khi tạo lịch trình.")

        overlap_policy = req.overlap_policy
        if not overlap_policy:
            overlap_policy = self._determine_default_overlap_policy(req.blueprint_id)

        task_queue = req.task_queue or config.DEFAULT_TASK_QUEUE
        temporal_schedule_id = f"sched-{uuid.uuid4().hex[:12]}"

        schedule_model = ScheduleModel(
            name=req.name.strip(),
            description=req.description,
            blueprint_id=req.blueprint_id.strip(),
            change_id=req.change_id,
            inputs=req.inputs or {},
            options_override=req.options_override,
            task_queue=task_queue,
            temporal_schedule_id=temporal_schedule_id,
            schedule_type=req.schedule_type,
            cron_expression=req.cron_expression,
            interval_seconds=req.interval_seconds,
            one_off_target_time=req.one_off_target_time,
            overlap_policy=overlap_policy,
            is_active=req.is_active,
        )
        saved = self.repo.create(schedule_model)

        # 2. Tạo Schedule trên Temporal Server
        try:
            await self.temporal_gateway.create_schedule(
                temporal_schedule_id=temporal_schedule_id,
                blueprint_id=req.blueprint_id,
                inputs=req.inputs,
                task_queue=task_queue,
                schedule_type=req.schedule_type,
                cron_expression=req.cron_expression,
                interval_seconds=req.interval_seconds,
                one_off_target_time=req.one_off_target_time,
                overlap_policy=overlap_policy,
                is_active=req.is_active,
                note=req.description or req.name,
                change_id=req.change_id,
                schedule_id=saved.id,
                triggered_by=f"schedule:{saved.name}",
                options_override=req.options_override,
            )
        except Exception as e:
            self.repo.delete(saved.id)
            raise

        logger.info(f"✅ Đã tạo thành công lịch trình '{saved.name}' (ID: {saved.id}, Temporal: {temporal_schedule_id})")

        return self._to_dto(saved)

    async def list_schedules(
        self,
        skip: int = 0,
        limit: int = 100,
        change_id: str | None = None,
        is_active: bool | None = None,
        sync_temporal: bool = True,
    ) -> list[ScheduleResponseDTO]:
        """Lấy danh sách các lịch trình kèm đồng bộ thông tin runtime từ Temporal."""
        models = self.repo.list_all(skip=skip, limit=limit, change_id=change_id, is_active=is_active)
        dtos = []
        for m in models:
            latest_wf_id = None
            latest_status = None
            if sync_temporal:
                try:
                    desc = await self.temporal_gateway.describe_schedule(m.temporal_schedule_id)
                    if desc and desc.info:
                        if desc.info.next_action_times:
                            m.next_run_at = desc.info.next_action_times[0]
                        if desc.info.running_actions:
                            latest_wf_id = desc.info.running_actions[-1].action.workflow_id
                            latest_status = "RUNNING"
                        elif desc.info.recent_actions:
                            last_act = desc.info.recent_actions[-1]
                            latest_wf_id = last_act.action.workflow_id
                            if hasattr(last_act, "actual_time"):
                                m.last_run_at = getattr(last_act, "actual_time")

                            # Tra cứu trạng thái hoàn tất từ DB hoặc Temporal
                            if hasattr(self.repo, "get_latest_run_info"):
                                _, db_status, _ = self.repo.get_latest_run_info(
                                    workflow_id=latest_wf_id, schedule_id=m.id
                                )
                                latest_status = db_status
                            if not latest_status and hasattr(self.temporal_gateway, "get_workflow_status"):
                                latest_status = await self.temporal_gateway.get_workflow_status(latest_wf_id)

                        # Nếu Temporal không lưu action nhưng DB có ghi nhận lượt chạy
                        if not latest_wf_id and hasattr(self.repo, "get_latest_run_info"):
                            db_wf_id, db_status, db_started_at = self.repo.get_latest_run_info(
                                schedule_id=m.id
                            )
                            if db_wf_id:
                                latest_wf_id = db_wf_id
                                latest_status = db_status
                                if not m.last_run_at and db_started_at:
                                    m.last_run_at = db_started_at

                        if desc.schedule and desc.schedule.state:
                            m.is_active = not desc.schedule.state.paused
                        self.repo.update(m)
                except Exception as e:
                    logger.debug(f"Không thể đồng bộ trạng thái Temporal cho {m.temporal_schedule_id}: {e}")

            # Fallback nếu describe Temporal lỗi hoặc không có gateway
            if not latest_status and hasattr(self.repo, "get_latest_run_info"):
                db_wf_id, db_status, db_started_at = self.repo.get_latest_run_info(
                    workflow_id=latest_wf_id, schedule_id=m.id
                )
                if db_status:
                    latest_status = db_status
                if db_wf_id and not latest_wf_id:
                    latest_wf_id = db_wf_id
                if db_started_at and not m.last_run_at:
                    m.last_run_at = db_started_at

            dto = self._to_dto(m)
            dto.latest_workflow_id = latest_wf_id
            dto.latest_run_status = latest_status
            dtos.append(dto)
        return dtos

    async def get_schedule(self, schedule_id: str) -> ScheduleResponseDTO:
        """Lấy chi tiết một lịch trình theo ID."""
        model = self.repo.get_by_id(schedule_id)
        if not model:
            raise ScheduleNotFoundError(f"Không tìm thấy lịch trình với ID '{schedule_id}'.")

        latest_wf_id = None
        latest_status = None
        try:
            desc = await self.temporal_gateway.describe_schedule(model.temporal_schedule_id)
            if desc and desc.info:
                if desc.info.next_action_times:
                    model.next_run_at = desc.info.next_action_times[0]
                if desc.info.running_actions:
                    latest_wf_id = desc.info.running_actions[-1].action.workflow_id
                    latest_status = "RUNNING"
                elif desc.info.recent_actions:
                    last_act = desc.info.recent_actions[-1]
                    latest_wf_id = last_act.action.workflow_id
                    if hasattr(last_act, "actual_time"):
                        model.last_run_at = getattr(last_act, "actual_time")

                    if hasattr(self.repo, "get_latest_run_info"):
                        _, db_status, _ = self.repo.get_latest_run_info(
                            workflow_id=latest_wf_id, schedule_id=model.id
                        )
                        latest_status = db_status
                    if not latest_status and hasattr(self.temporal_gateway, "get_workflow_status"):
                        latest_status = await self.temporal_gateway.get_workflow_status(latest_wf_id)

                if not latest_wf_id and hasattr(self.repo, "get_latest_run_info"):
                    db_wf_id, db_status, db_started_at = self.repo.get_latest_run_info(
                        schedule_id=model.id
                    )
                    if db_wf_id:
                        latest_wf_id = db_wf_id
                        latest_status = db_status
                        if not model.last_run_at and db_started_at:
                            model.last_run_at = db_started_at

                if desc.schedule and desc.schedule.state:
                    model.is_active = not desc.schedule.state.paused
                self.repo.update(model)
        except Exception:
            pass

        if not latest_status and hasattr(self.repo, "get_latest_run_info"):
            db_wf_id, db_status, db_started_at = self.repo.get_latest_run_info(
                workflow_id=latest_wf_id, schedule_id=model.id
            )
            if db_status:
                latest_status = db_status
            if db_wf_id and not latest_wf_id:
                latest_wf_id = db_wf_id
            if db_started_at and not model.last_run_at:
                model.last_run_at = db_started_at

        dto = self._to_dto(model)
        dto.latest_workflow_id = latest_wf_id
        dto.latest_run_status = latest_status
        return dto

    async def update_schedule(self, schedule_id: str, req: UpdateScheduleRequest) -> ScheduleResponseDTO:
        """Cập nhật toàn bộ thông tin và cấu hình lịch trình (DB + Temporal)."""
        model = self.repo.get_by_id(schedule_id)
        if not model:
            raise ScheduleNotFoundError(f"Không tìm thấy lịch trình với ID '{schedule_id}'.")

        # Cập nhật các trường được truyền
        if req.name is not None:
            model.name = req.name.strip()
        if req.description is not None:
            model.description = req.description
        if req.inputs is not None:
            model.inputs = req.inputs
        if req.options_override is not None:
            model.options_override = req.options_override
        if req.schedule_type is not None:
            model.schedule_type = req.schedule_type
        if req.cron_expression is not None:
            model.cron_expression = req.cron_expression
        if req.interval_seconds is not None:
            model.interval_seconds = req.interval_seconds
        if req.one_off_target_time is not None:
            model.one_off_target_time = req.one_off_target_time
        if req.overlap_policy is not None:
            model.overlap_policy = req.overlap_policy
        if req.is_active is not None:
            model.is_active = req.is_active

        # Đồng bộ cấu hình sang Temporal Server
        try:
            await self.temporal_gateway.update_schedule(
                temporal_schedule_id=model.temporal_schedule_id,
                schedule_type=model.schedule_type,
                cron_expression=model.cron_expression,
                interval_seconds=model.interval_seconds,
                one_off_target_time=model.one_off_target_time,
                overlap_policy=model.overlap_policy,
                is_active=model.is_active,
            )
        except Exception as e:
            logger.warning(f"Lỗi khi cập nhật Temporal Schedule '{model.temporal_schedule_id}': {e}")

        updated = self.repo.update(model)
        logger.info(f"✅ Đã cập nhật thành công lịch trình '{updated.name}' (ID: {updated.id})")
        return self._to_dto(updated)

    async def toggle_active(self, schedule_id: str, is_active: bool) -> ScheduleResponseDTO:
        """Bật (Unpause) hoặc Tắt (Pause) lịch trình."""
        model = self.repo.get_by_id(schedule_id)
        if not model:
            raise ScheduleNotFoundError(f"Không tìm thấy lịch trình với ID '{schedule_id}'.")

        if is_active:
            await self.temporal_gateway.unpause_schedule(model.temporal_schedule_id, note="Kích hoạt bởi người dùng")
        else:
            await self.temporal_gateway.pause_schedule(model.temporal_schedule_id, note="Tạm dừng bởi người dùng")

        model.is_active = is_active
        updated = self.repo.update(model)
        return self._to_dto(updated)

    async def trigger_now(self, schedule_id: str) -> ScheduleTriggerResultDTO:
        """Kích hoạt lịch trình chạy ngay lập tức ngoài lịch."""
        model = self.repo.get_by_id(schedule_id)
        if not model:
            raise ScheduleNotFoundError(f"Không tìm thấy lịch trình với ID '{schedule_id}'.")

        wf_id = await self.temporal_gateway.trigger_schedule(model.temporal_schedule_id)
        model.last_run_at = datetime.datetime.now(datetime.timezone.utc)
        self.repo.update(model)

        return ScheduleTriggerResultDTO(
            schedule_id=model.id,
            temporal_schedule_id=model.temporal_schedule_id,
            workflow_id=wf_id,
            message=f"Đã gửi lệnh kích hoạt chạy ngay lập tức cho lịch trình '{model.name}'.",
            triggered_at=datetime.datetime.now(datetime.timezone.utc),
        )

    async def delete_schedule(self, schedule_id: str) -> bool:
        """Xóa hoàn toàn lịch trình khỏi Temporal Server và Database."""
        model = self.repo.get_by_id(schedule_id)
        if not model:
            raise ScheduleNotFoundError(f"Không tìm thấy lịch trình với ID '{schedule_id}'.")

        await self.temporal_gateway.delete_schedule(model.temporal_schedule_id)
        return self.repo.delete(schedule_id)

    def _to_dto(self, model: ScheduleModel) -> ScheduleResponseDTO:
        change_name = model.change.name if model.change else None
        return ScheduleResponseDTO(
            id=model.id or "mock_id",
            name=model.name,
            description=model.description,
            blueprint_id=model.blueprint_id,
            change_id=model.change_id,
            change_name=change_name,
            inputs=model.inputs or {},
            options_override=model.options_override,
            task_queue=model.task_queue,
            temporal_schedule_id=model.temporal_schedule_id,
            schedule_type=model.schedule_type,
            cron_expression=model.cron_expression,
            interval_seconds=model.interval_seconds,
            one_off_target_time=model.one_off_target_time,
            overlap_policy=model.overlap_policy,
            is_active=model.is_active,
            last_run_at=model.last_run_at,
            next_run_at=model.next_run_at,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
