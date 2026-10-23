from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.dependencies.dispatcher import get_unified_dispatcher_service
from backend.app.api.dependencies.execution_history import (
    get_history_query_service,
    get_history_sync_service,
)
from backend.app.api.v1.executions.requests import (
    ExecutionFilterQuery,
    SyncExecutionRequest,
    UnifiedDispatchRequest,
)
from backend.app.api.v1.executions.responses import (
    PlanRunDetailResponse,
    PlanRunListItemResponse,
    PlanRunListPaginationResponse,
    SyncExecutionResponse,
    UnifiedDispatchItemResponse,
    UnifiedDispatchResponse,
    WorkflowSnapshotResponse,
)
from backend.app.domains.dispatcher.application.dtos.unified_dispatch_dtos import (
    UnifiedDispatchCommand,
)
from backend.app.domains.dispatcher.application.services.unified_dispatch_service import (
    UnifiedDispatchService,
)
from backend.app.domains.dispatcher.domain.exceptions import (
    InvalidPlanInputError,
    WorkflowDispatchError,
)
from backend.app.domains.execution_history.application.dtos.sync_history_dtos import (
    ExecutionHistoryFilterDTO,
    SyncWorkflowRequestDTO,
)
from backend.app.domains.execution_history.application.services.execution_history_query_service import (
    ExecutionHistoryQueryService,
)
from backend.app.domains.execution_history.application.services.execution_history_sync_service import (
    ExecutionHistorySyncService,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/executions", tags=["Execution Engine & Monitoring"])


@router.post(
    "/dispatch",
    response_model=UnifiedDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Cổng kích hoạt thực thi duy nhất (Unified Dispatch)",
    description="Kích hoạt kịch bản theo Change đơn lẻ, hàng loạt nhiều Change, hoặc Blueprint ad-hoc. Hỗ trợ tùy chọn dry_run.",
)
async def dispatch_execution(
    request: UnifiedDispatchRequest,
    dispatcher_service: UnifiedDispatchService = Depends(get_unified_dispatcher_service),
) -> UnifiedDispatchResponse:
    try:
        cmd = UnifiedDispatchCommand(
            change_ids=request.change_ids,
            blueprint_id=request.blueprint_id,
            inputs=request.inputs,
            options_override=request.options_override,
            dry_run=request.dry_run,
            run_name=request.run_name,
            triggered_by=request.triggered_by,
            task_queue=request.task_queue,
        )
        res = await dispatcher_service.dispatch(cmd)
        return UnifiedDispatchResponse(
            total=res.total,
            successful_count=res.successful_count,
            failed_count=res.failed_count,
            batch_id=res.batch_id,
            items=[
                UnifiedDispatchItemResponse(
                    change_id=it.change_id,
                    change_name=it.change_name,
                    blueprint_id=it.blueprint_id,
                    workflow_id=it.workflow_id,
                    run_name=it.run_name,
                    status=it.status,
                    dry_run=it.dry_run,
                    dispatched_at=it.dispatched_at,
                    message=it.message,
                    error_message=it.error_message,
                )
                for it in res.items
            ],
        )
    except InvalidPlanInputError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except WorkflowDispatchError as err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi dispatch execution: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi kích hoạt: {err}",
        ) from err


@router.get(
    "",
    response_model=PlanRunListPaginationResponse,
    summary="Lấy danh sách các lượt chạy RPA",
    description="Truy vấn danh sách lịch sử thực thi các Plan/Blueprint với hỗ trợ phân trang và bộ lọc theo trạng thái, blueprint_id, change_id, batch_id, thời gian.",
)
def list_executions(
    blueprint_id: str | None = Query(None, description="Lọc theo mã Blueprint"),
    status_filter: str | None = Query(None, alias="status", description="Lọc theo trạng thái"),
    workflow_id: str | None = Query(None, description="Lọc theo Workflow ID"),
    run_name: str | None = Query(None, description="Lọc theo tên phiên chạy"),
    change_id: str | None = Query(None, description="Lọc theo Change ID"),
    batch_id: str | None = Query(None, description="Lọc theo Batch ID"),
    page: int = Query(1, ge=1, description="Số trang hiện tại"),
    page_size: int = Query(50, ge=1, le=100, description="Kích thước trang"),
    query_service: ExecutionHistoryQueryService = Depends(get_history_query_service),
) -> PlanRunListPaginationResponse:
    try:
        offset = (page - 1) * page_size
        filter_dto = ExecutionHistoryFilterDTO(
            blueprint_id=blueprint_id,
            status=status_filter,
            workflow_id=workflow_id,
            run_name=run_name,
            change_id=change_id,
            batch_id=batch_id,
            limit=page_size,
            offset=offset,
        )

        result = query_service.list_runs(filter_dto)
        return PlanRunListPaginationResponse(
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"],
            total_pages=result["total_pages"],
            items=result["items"],
        )
    except Exception as err:
        logger.exception(f"🔥 Lỗi khi truy vấn danh sách executions: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi truy vấn lịch sử thực thi: {err}",
        ) from err


@router.get(
    "/{id}",
    response_model=PlanRunDetailResponse,
    summary="Lấy chi tiết lượt chạy thông minh (theo Database ID hoặc Workflow ID)",
    description="Tự động nhận diện ID truyền vào là Database UUID hay Temporal Workflow ID để trả về chi tiết lượt chạy.",
)
def get_execution_detail(
    id: str,
    query_service: ExecutionHistoryQueryService = Depends(get_history_query_service),
) -> PlanRunDetailResponse:
    run = query_service.get_run_smart(id)
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy lượt chạy với định danh '{id}'.",
        )
    return run


@router.get(
    "/by-workflow/{workflow_id}",
    response_model=PlanRunDetailResponse,
    summary="Lấy chi tiết lượt chạy theo Temporal Workflow ID (Tương thích ngược)",
    deprecated=True,
)
def get_execution_by_workflow_id(
    workflow_id: str,
    query_service: ExecutionHistoryQueryService = Depends(get_history_query_service),
) -> PlanRunDetailResponse:
    return get_execution_detail(id=workflow_id, query_service=query_service)



@router.get(
    "/{workflow_id}/snapshots",
    response_model=list[WorkflowSnapshotResponse],
    summary="Lấy danh sách snapshots tiến độ realtime của workflow",
)
def get_workflow_snapshots(
    workflow_id: str,
    query_service: ExecutionHistoryQueryService = Depends(get_history_query_service),
) -> list[WorkflowSnapshotResponse]:
    return query_service.get_workflow_snapshots(workflow_id)


@router.post(
    "/{workflow_id}/sync",
    response_model=SyncExecutionResponse,
    summary="Đồng bộ thủ công trạng thái thực thi từ Temporal vào Database",
    description="Thực hiện truy vấn hoặc lấy kết quả cuối cùng từ Temporal Workflow để cập nhật vào PostgreSQL.",
)
async def sync_workflow_execution(
    workflow_id: str,
    payload: SyncExecutionRequest | None = None,
    sync_service: ExecutionHistorySyncService = Depends(get_history_sync_service),
) -> SyncExecutionResponse:
    req = payload or SyncExecutionRequest()
    dto = SyncWorkflowRequestDTO(
        workflow_id=workflow_id,
        run_name=req.run_name,
        triggered_by=req.triggered_by,
        sync_mode=req.sync_mode,
    )

    result = await sync_service.sync_workflow_execution(dto)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=result.error_message or "Đồng bộ từ Temporal thất bại.",
        )

    return SyncExecutionResponse(
        success=result.success,
        workflow_id=result.workflow_id,
        status=result.status,
        plan_run_id=result.plan_run_id,
        synced_actions_count=result.synced_actions_count,
        is_live_snapshot=result.is_live_snapshot,
        error_message=result.error_message,
    )


@router.get(
    "/batch/{batch_id}",
    response_model=list[PlanRunListItemResponse],
    summary="Lấy danh sách các lượt chạy thuộc một nhóm batch",
    description="Truy vấn danh sách trạng thái của tất cả các kịch bản được kích hoạt trong cùng một đợt batch.",
)
def get_batch_executions(
    batch_id: str,
    query_service: ExecutionHistoryQueryService = Depends(get_history_query_service),
) -> list[PlanRunListItemResponse]:
    return query_service.get_runs_by_batch_id(batch_id)

