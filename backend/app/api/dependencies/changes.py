from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies.compiler import get_blueprint_registry
from backend.app.api.dependencies.database import get_db
from backend.app.domains.changes.application.services.change_service import (
    ChangeService,
)
from backend.app.domains.changes.factory import create_change_service
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)


def get_change_service(
    db: Session = Depends(get_db),
    registry: BlueprintRegistryService = Depends(get_blueprint_registry),
) -> ChangeService:
    """Dependency inject ChangeService kèm DB session và Blueprint registry."""
    return create_change_service(session=db, registry_service=registry)


__all__ = ["get_change_service"]
