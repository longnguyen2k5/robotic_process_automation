from __future__ import annotations

from abc import ABC, abstractmethod

from backend.app.infrastructure.database.models import ScheduleModel


class IScheduleRepository(ABC):
    """Interface định nghĩa các thao tác lưu trữ lịch trình Schedule trong Database."""

    @abstractmethod
    def create(self, schedule: ScheduleModel) -> ScheduleModel:
        pass

    @abstractmethod
    def get_by_id(self, schedule_id: str) -> ScheduleModel | None:
        pass

    @abstractmethod
    def get_by_temporal_id(self, temporal_schedule_id: str) -> ScheduleModel | None:
        pass

    @abstractmethod
    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        change_id: str | None = None,
        is_active: bool | None = None,
    ) -> list[ScheduleModel]:
        pass

    @abstractmethod
    def update(self, schedule: ScheduleModel) -> ScheduleModel:
        pass

    @abstractmethod
    def delete(self, schedule_id: str) -> bool:
        pass

    @abstractmethod
    def get_latest_run_info(
        self, workflow_id: str | None = None, schedule_id: str | None = None
    ) -> tuple[str | None, str | None, Any | None]:
        """Tra cứu workflow_id, status, và started_at của lượt chạy gần nhất."""
        pass
