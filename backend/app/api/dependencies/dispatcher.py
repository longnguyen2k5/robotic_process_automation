from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies.compiler import get_blueprint_registry
from backend.app.api.dependencies.database import get_db
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
    PlanDispatcherService,
)
from backend.app.domains.dispatcher.application.services.unified_dispatch_service import (
    UnifiedDispatchService,
)
from backend.app.domains.dispatcher.factory import (
    create_plan_dispatcher_service,
    create_unified_dispatch_service,
)


def get_dispatcher_service(
    db: Session = Depends(get_db),
) -> PlanDispatcherService:
    """Dependency cung cấp PlanDispatcherService đã inject DB session để lưu vết."""
    return create_plan_dispatcher_service(session=db)


def get_unified_dispatcher_service(
    db: Session = Depends(get_db),
    registry: BlueprintRegistryService = Depends(get_blueprint_registry),
) -> UnifiedDispatchService:
    """Dependency cung cấp UnifiedDispatchService tích hợp DB session, repository và registry."""
    return create_unified_dispatch_service(session=db, registry_service=registry)


__all__ = ["get_dispatcher_service", "get_unified_dispatcher_service"]

