from __future__ import annotations

from typing import TYPE_CHECKING

from backend.app.domains.schedules.domain.interfaces.schedule_repository_interface import (
    IScheduleRepository,
)
from backend.app.infrastructure.database.models import ScheduleModel
from sqlalchemy.orm import joinedload

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class SqlScheduleRepository(IScheduleRepository):
    """Triển khai IScheduleRepository sử dụng SQLAlchemy ORM."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, schedule: ScheduleModel) -> ScheduleModel:
        self.session.add(schedule)
        self.session.commit()
        self.session.refresh(schedule)
        return schedule

    def get_by_id(self, schedule_id: str) -> ScheduleModel | None:
        return (
            self.session.query(ScheduleModel)
            .options(joinedload(ScheduleModel.change))
            .filter(ScheduleModel.id == schedule_id)
            .first()
        )

    def get_by_temporal_id(self, temporal_schedule_id: str) -> ScheduleModel | None:
        return (
            self.session.query(ScheduleModel)
            .options(joinedload(ScheduleModel.change))
            .filter(ScheduleModel.temporal_schedule_id == temporal_schedule_id)
            .first()
        )

    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        change_id: str | None = None,
        is_active: bool | None = None,
    ) -> list[ScheduleModel]:
        query = self.session.query(ScheduleModel).options(joinedload(ScheduleModel.change))

        if change_id:
            query = query.filter(ScheduleModel.change_id == change_id)
        if is_active is not None:
            query = query.filter(ScheduleModel.is_active == is_active)

        return (
            query.order_by(ScheduleModel.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def update(self, schedule: ScheduleModel) -> ScheduleModel:
        self.session.commit()
        self.session.refresh(schedule)
        return schedule

    def delete(self, schedule_id: str) -> bool:
        schedule = self.session.query(ScheduleModel).filter(ScheduleModel.id == schedule_id).first()
        if schedule:
            self.session.delete(schedule)
            self.session.commit()
            return True
        return False

    def get_latest_run_info(
        self, workflow_id: str | None = None, schedule_id: str | None = None
    ) -> tuple[str | None, str | None, Any | None]:
        """Tra cứu workflow_id, status, và started_at của lượt chạy gần nhất trong DB."""
        from backend.app.infrastructure.database.models import PlanRunModel
        run: PlanRunModel | None = None
        if workflow_id:
            run = (
                self.session.query(PlanRunModel)
                .filter(PlanRunModel.workflow_id == workflow_id)
                .first()
            )
        if not run and schedule_id:
            run = (
                self.session.query(PlanRunModel)
                .filter(PlanRunModel.schedule_id == schedule_id)
                .order_by(PlanRunModel.started_at.desc())
                .first()
            )
        if run:
            return run.workflow_id, run.status, run.started_at
        return None, None, None
