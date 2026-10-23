from __future__ import annotations

from typing import TYPE_CHECKING

from backend.app.domains.dispatcher.application.mappers.plan_run_input_mapper import (
    PlanRunInputMapper,
)
from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
    PlanDispatcherService,
)
from backend.app.domains.dispatcher.domain.services.workflow_id_generator import (
    DefaultWorkflowIdGenerator,
)
from backend.app.domains.dispatcher.infrastructure.temporal_workflow_dispatcher import (
    TemporalWorkflowDispatcher,
)

if TYPE_CHECKING:
    from backend.app.domains.execution_history.factory import (
        create_execution_history_sync_service,
    )
    from sqlalchemy.orm import Session
    from temporalio.client import Client


def create_plan_dispatcher_service(
    session: Session | None = None,
    temporal_client: Client | None = None,
) -> PlanDispatcherService:
    """
    Factory helper khởi tạo PlanDispatcherService với đầy đủ các tầng phụ thuộc.
    Nếu truyền SQLAlchemy session, service sẽ tự động tích hợp ExecutionHistorySyncService
    để lưu vết trạng thái khởi chạy ban đầu vào Database.
    """
    dispatcher = TemporalWorkflowDispatcher(client=temporal_client)
    id_generator = DefaultWorkflowIdGenerator()
    mapper = PlanRunInputMapper()

    history_sync_service = None
    if session is not None:
        from backend.app.domains.execution_history.factory import (
            create_execution_history_sync_service,
        )

        history_sync_service = create_execution_history_sync_service(
            session=session,
            temporal_client=temporal_client,
        )

    return PlanDispatcherService(
        dispatcher=dispatcher,
        id_generator=id_generator,
        mapper=mapper,
        history_sync_service=history_sync_service,
    )


def create_unified_dispatch_service(
    session: Session,
    temporal_client: Client | None = None,
    registry_service: Any | None = None,
) -> UnifiedDispatchService:
    """
    Factory helper khởi tạo UnifiedDispatchService tích hợp đầy đủ PlanDispatcherService,
    ChangeRepository và BlueprintRegistryService.
    """
    from backend.app.domains.changes.infrastructure.repositories.change_repository import (
        ChangeRepository,
    )
    from backend.app.domains.dispatcher.application.services.unified_dispatch_service import (
        UnifiedDispatchService,
    )

    plan_dispatcher = create_plan_dispatcher_service(
        session=session,
        temporal_client=temporal_client,
    )
    change_repo = ChangeRepository(session=session)
    return UnifiedDispatchService(
        dispatcher=plan_dispatcher,
        change_repo=change_repo,
        registry=registry_service,
    )

