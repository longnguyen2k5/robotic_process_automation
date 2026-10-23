from __future__ import annotations

from typing import TYPE_CHECKING

from backend.app.domains.changes.application.services.change_service import (
    ChangeService,
)
from backend.app.domains.changes.infrastructure.repositories.change_repository import (
    ChangeRepository,
)
from backend.app.domains.dispatcher.factory import create_plan_dispatcher_service

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from temporalio.client import Client


def create_change_service(
    session: Session,
    temporal_client: Client | None = None,
    registry_service: Any | None = None,
) -> ChangeService:
    """
    Factory helper khởi tạo ChangeService với ChangeRepository, PlanDispatcherService và RegistryService.
    """
    repository = ChangeRepository(session=session)
    dispatcher_service = create_plan_dispatcher_service(
        session=session,
        temporal_client=temporal_client,
    )
    return ChangeService(
        repository=repository,
        dispatcher_service=dispatcher_service,
        registry_service=registry_service,
    )
