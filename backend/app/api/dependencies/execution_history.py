from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies.database import get_db
from backend.app.domains.execution_history.application.services.execution_history_query_service import (
    ExecutionHistoryQueryService,
)
from backend.app.domains.execution_history.application.services.execution_history_sync_service import (
    ExecutionHistorySyncService,
)
from backend.app.domains.execution_history.factory import (
    create_execution_history_query_service,
    create_execution_history_sync_service,
)


def get_history_query_service(
    db: Session = Depends(get_db),
) -> ExecutionHistoryQueryService:
    """Dependency cung cấp ExecutionHistoryQueryService."""
    return create_execution_history_query_service(session=db)


def get_history_sync_service(
    db: Session = Depends(get_db),
) -> ExecutionHistorySyncService:
    """Dependency cung cấp ExecutionHistorySyncService."""
    return create_execution_history_sync_service(session=db)


__all__ = [
    "get_history_query_service",
    "get_history_sync_service",
]
