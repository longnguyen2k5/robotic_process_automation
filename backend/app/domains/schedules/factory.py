from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.app.domains.schedules.application.services.schedule_service import (
    ScheduleService,
)
from backend.app.domains.schedules.infrastructure.repositories.sql_schedule_repository import (
    SqlScheduleRepository,
)
from backend.app.domains.schedules.infrastructure.temporal.temporal_schedule_gateway import (
    TemporalScheduleGateway,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from temporalio.client import Client


def create_schedule_service(
    session: Session,
    temporal_client: Client | None = None,
    registry_service: Any | None = None,
) -> ScheduleService:
    """Factory helper khởi tạo ScheduleService với đầy đủ dependencies."""
    repo = SqlScheduleRepository(session=session)
    temporal_gateway = TemporalScheduleGateway(client=temporal_client)
    return ScheduleService(
        repo=repo,
        temporal_gateway=temporal_gateway,
        registry=registry_service,
    )
