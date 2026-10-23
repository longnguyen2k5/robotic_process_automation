from __future__ import annotations

from backend.app.domains.execution_history.application.mappers.execution_history_mapper import (
    ExecutionHistoryMapper,
)
from backend.app.domains.execution_history.application.services.execution_history_query_service import (
    ExecutionHistoryQueryService,
)
from backend.app.domains.execution_history.application.services.execution_history_sync_service import (
    ExecutionHistorySyncService,
)
from backend.app.domains.execution_history.application.services.temporal_execution_fetcher import (
    TemporalExecutionFetcherService,
)
from backend.app.domains.execution_history.infrastructure.repositories.execution_history_repository import (
    ExecutionHistoryRepository,
)
from sqlalchemy.orm import Session
from temporalio.client import Client


def create_execution_history_sync_service(
    session: Session,
    temporal_client: Client | None = None,
) -> ExecutionHistorySyncService:
    """
    Factory helper khởi tạo ExecutionHistorySyncService với đầy đủ các tầng phụ thuộc.
    """
    repository = ExecutionHistoryRepository(session)
    fetcher = TemporalExecutionFetcherService(client=temporal_client)
    mapper = ExecutionHistoryMapper()
    return ExecutionHistorySyncService(
        fetcher=fetcher,
        repository=repository,
        mapper=mapper,
    )


def create_execution_history_query_service(
    session: Session,
) -> ExecutionHistoryQueryService:
    """
    Factory helper khởi tạo ExecutionHistoryQueryService để truy vấn dữ liệu từ DB.
    """
    repository = ExecutionHistoryRepository(session)
    return ExecutionHistoryQueryService(repository=repository)
