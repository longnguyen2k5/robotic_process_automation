from __future__ import annotations

import logging
from typing import Any

from temporalio import activity

from backend.app.domains.execution_history.application.mappers.execution_history_mapper import (
    ExecutionHistoryMapper,
)
from backend.app.domains.execution_history.infrastructure.repositories.execution_history_repository import (
    ExecutionHistoryRepository,
)
from backend.app.infrastructure.database.session import get_db_session

logger = logging.getLogger(__name__)


class ExecutionHistoryActivities:
    """Activities phục vụ việc tự động đăng ký và lưu trữ trạng thái thực thi vào Database.

    Tái sử dụng trực tiếp domain execution_history và mở DB session an toàn bên trong Activity.
    """

    def __init__(self, mapper: ExecutionHistoryMapper | None = None) -> None:
        self.mapper = mapper or ExecutionHistoryMapper()

    @activity.defn(name="record_workflow_start_activity")
    async def record_workflow_start_activity(self, data: dict[str, Any]) -> str:
        """Tự động ghi nhận bản ghi khởi tạo ban đầu (trạng thái RUNNING) vào PostgreSQL."""
        workflow_id = data["workflow_id"]
        blueprint_id = data["blueprint_id"]
        run_name = data.get("run_name")
        inputs = data.get("inputs")
        triggered_by = data.get("triggered_by")
        change_id = data.get("change_id")
        schedule_id = data.get("schedule_id")
        batch_id = data.get("batch_id")

        try:
            with get_db_session() as session:
                repo = ExecutionHistoryRepository(session)
                existing = repo.get_by_workflow_id(workflow_id)
                if existing:
                    existing.status = "RUNNING"
                    existing.blueprint_id = blueprint_id
                    existing.run_name = run_name or existing.run_name
                    existing.inputs = inputs or existing.inputs
                    existing.triggered_by = triggered_by or existing.triggered_by
                    if change_id:
                        existing.change_id = change_id
                    if schedule_id:
                        existing.schedule_id = schedule_id
                    if batch_id:
                        existing.batch_id = batch_id
                    saved = repo.save_plan_run(existing)
                    return saved.id

                initial_model = self.mapper.from_dispatch_to_initial_model(
                    workflow_id=workflow_id,
                    blueprint_id=blueprint_id,
                    run_name=run_name,
                    inputs=inputs,
                    triggered_by=triggered_by,
                    change_id=change_id,
                    schedule_id=schedule_id,
                    batch_id=batch_id,
                )
                saved = repo.save_plan_run(initial_model)
                logger.info(
                    f"📝 [Activity] Đã tự động tạo entry DB cho workflow '{workflow_id}' (ID: {saved.id}, status: RUNNING)"
                )
                return saved.id
        except Exception as e:
            logger.warning(f"⚠️ [Activity] Không thể ghi nhận workflow start cho '{workflow_id}': {e}")
            return ""

    @activity.defn(name="record_workflow_finish_activity")
    async def record_workflow_finish_activity(self, data: dict[str, Any]) -> str:
        """Tự động lưu toàn bộ kết quả cuối cùng PlanResultDTO vào PostgreSQL khi kết thúc."""
        workflow_id = data["workflow_id"]
        plan_result = data["plan_result"]
        run_name = data.get("run_name")
        inputs = data.get("inputs")
        triggered_by = data.get("triggered_by")
        change_id = data.get("change_id")
        schedule_id = data.get("schedule_id")
        batch_id = data.get("batch_id")

        try:
            with get_db_session() as session:
                repo = ExecutionHistoryRepository(session)
                existing = repo.get_by_workflow_id(workflow_id)
                plan_run_model = self.mapper.from_plan_result_to_model(
                    plan_result=plan_result,
                    run_name=run_name,
                    inputs=inputs,
                    triggered_by=triggered_by,
                    existing_model=existing,
                    change_id=change_id,
                    schedule_id=schedule_id,
                    batch_id=batch_id,
                )
                saved = repo.save_plan_run(plan_run_model)
                logger.info(
                    f"💾 [Activity] Đã tự động lưu kết quả cuối cùng cho workflow '{workflow_id}' "
                    f"-> Status: {saved.status}, Actions: {len(saved.action_results)}"
                )
                return saved.id
        except Exception as e:
            logger.warning(f"⚠️ [Activity] Không thể ghi nhận workflow finish cho '{workflow_id}': {e}")
            return ""
