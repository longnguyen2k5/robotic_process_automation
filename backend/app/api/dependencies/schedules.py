from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies.compiler import get_blueprint_registry
from backend.app.api.dependencies.database import get_db
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.schedules.application.services.schedule_service import (
    ScheduleService,
)
from backend.app.domains.schedules.factory import create_schedule_service


def get_schedule_service(
    db: Session = Depends(get_db),
    registry: BlueprintRegistryService = Depends(get_blueprint_registry),
) -> ScheduleService:
    """Dependency inject ScheduleService kèm DB session và Blueprint registry."""
    return create_schedule_service(session=db, registry_service=registry)


__all__ = ["get_schedule_service"]
