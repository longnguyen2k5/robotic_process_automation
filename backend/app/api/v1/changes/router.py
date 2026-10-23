from __future__ import annotations

import logging
import math
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.dependencies.changes import get_change_service
from backend.app.api.v1.changes.requests import (
    ChangeBatchDispatchRequest,
    ChangeCreateRequest,
    ChangeUpdateRequest,
)
from backend.app.api.v1.changes.responses import (
    BatchDispatchItemResponse,
    BatchDispatchResponse,
    ChangeListPaginationResponse,
    ChangeResponse,
)
from backend.app.domains.changes.application.dtos.change_dtos import (
    ChangeFilterDTO,
    CreateChangeDTO,
    UpdateChangeDTO,
)
from backend.app.domains.changes.application.services.change_service import (
    ChangeService,
)
from backend.app.domains.changes.domain.exceptions import (
    ChangeNotFoundError,
    InvalidChangeDataError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/changes", tags=["Change Management & Batch Dispatch"])


@router.post(
    "",
    response_model=ChangeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Lưu kịch bản cấu hình mới (Change)",
    description="Lưu lại cấu hình Blueprint kèm đầy đủ tham số Intent inputs đã điền.",
)
def create_change(
    request: ChangeCreateRequest,
    service: ChangeService = Depends(get_change_service),
) -> ChangeResponse:
    try:
        dto = CreateChangeDTO(
            name=request.name,
            blueprint_id=request.blueprint_id,
            inputs=request.inputs,
            description=request.description,
            options_override=request.options_override,
            tags=request.tags,
        )
        res = service.create_change(dto)
        return ChangeResponse(**res.model_dump())
    except InvalidChangeDataError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi tạo Change: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi lưu Change: {err}",
        ) from err


@router.get(
    "",
    response_model=ChangeListPaginationResponse,
    summary="Lấy danh sách các Change đã lưu",
    description="Truy vấn danh sách kịch bản với bộ lọc tìm kiếm theo tên, blueprint_id, tags và phân trang.",
)
def list_changes(
    search: str | None = Query(None, description="Tìm kiếm theo tên Change"),
    blueprint_id: str | None = Query(None, description="Lọc theo Blueprint ID"),
    tag: str | None = Query(None, description="Lọc theo tag"),
    page: int = Query(1, ge=1, description="Số trang hiện tại"),
    page_size: int = Query(50, ge=1, le=100, description="Kích thước trang"),
    service: ChangeService = Depends(get_change_service),
) -> ChangeListPaginationResponse:
    try:
        offset = (page - 1) * page_size
        filter_dto = ChangeFilterDTO(
            blueprint_id=blueprint_id,
            search=search,
            tag=tag,
            limit=page_size,
            offset=offset,
        )
        items, total = service.list_changes(filter_dto)
        total_pages = math.ceil(total / page_size) if total > 0 else 1

        return ChangeListPaginationResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=[ChangeResponse(**item.model_dump()) for item in items],
        )
    except Exception as err:
        logger.exception(f"Lỗi khi truy vấn danh sách Changes: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi truy vấn danh sách Change: {err}",
        ) from err


@router.get(
    "/{change_id}",
    response_model=ChangeResponse,
    summary="Lấy chi tiết 1 Change theo ID",
)
def get_change(
    change_id: str,
    service: ChangeService = Depends(get_change_service),
) -> ChangeResponse:
    try:
        res = service.get_change(change_id)
        return ChangeResponse(**res.model_dump())
    except ChangeNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi lấy Change {change_id}: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {err}",
        ) from err


@router.put(
    "/{change_id}",
    response_model=ChangeResponse,
    summary="Cập nhật thông tin hoặc tham số inputs của Change",
)
def update_change(
    change_id: str,
    request: ChangeUpdateRequest,
    service: ChangeService = Depends(get_change_service),
) -> ChangeResponse:
    try:
        dto = UpdateChangeDTO(
            name=request.name,
            description=request.description,
            inputs=request.inputs,
            options_override=request.options_override,
            tags=request.tags,
        )
        res = service.update_change(change_id, dto)
        return ChangeResponse(**res.model_dump())
    except ChangeNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except InvalidChangeDataError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi cập nhật Change {change_id}: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {err}",
        ) from err


@router.delete(
    "/{change_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa một Change",
)
def delete_change(
    change_id: str,
    service: ChangeService = Depends(get_change_service),
) -> None:
    try:
        service.delete_change(change_id)
    except ChangeNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi xóa Change {change_id}: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {err}",
        ) from err


@router.post(
    "/dispatch",
    response_model=BatchDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Kích hoạt chạy danh sách kịch bản (Batch Dispatch - Deprecated, dùng /executions/dispatch)",
    deprecated=True,
    description="Nhận danh sách change_ids, nạp cấu hình tham số từ Database và kích hoạt chạy qua hệ thống Dispatcher.",
)
async def dispatch_changes(
    request: ChangeBatchDispatchRequest,
    service: ChangeService = Depends(get_change_service),
) -> BatchDispatchResponse:
    try:
        res = await service.dispatch_changes(
            change_ids=request.change_ids,
            triggered_by=request.triggered_by,
        )
        return BatchDispatchResponse(
            total=res.total,
            successful_count=res.successful_count,
            failed_count=res.failed_count,
            batch_id=res.batch_id,
            items=[
                BatchDispatchItemResponse(
                    change_id=it.change_id,
                    change_name=it.change_name,
                    blueprint_id=it.blueprint_id,
                    workflow_id=it.workflow_id,
                    run_name=it.run_name,
                    status=it.status,
                    message=it.message,
                    error_message=it.error_message,
                )
                for it in res.items
            ],
        )
    except Exception as err:
        logger.exception(f"Lỗi khi dispatch batch changes: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi kích hoạt batch changes: {err}",
        ) from err


@router.post(
    "/{change_id}/dispatch",
    response_model=BatchDispatchItemResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Kích hoạt chạy riêng 1 Change (Deprecated, dùng /executions/dispatch)",
    deprecated=True,
)

async def dispatch_single_change(
    change_id: str,
    triggered_by: str = Query("api_user", description="Người kích hoạt"),
    service: ChangeService = Depends(get_change_service),
) -> BatchDispatchItemResponse:
    try:
        res = await service.dispatch_changes(
            change_ids=[change_id],
            triggered_by=triggered_by,
        )
        if not res.items:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không thể kích hoạt kịch bản ID '{change_id}'.",
            )
        item = res.items[0]
        return BatchDispatchItemResponse(
            change_id=item.change_id,
            change_name=item.change_name,
            blueprint_id=item.blueprint_id,
            workflow_id=item.workflow_id,
            run_name=item.run_name,
            status=item.status,
            message=item.message,
            error_message=item.error_message,
        )
    except HTTPException:
        raise
    except Exception as err:
        logger.exception(f"Lỗi khi dispatch single change {change_id}: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {err}",
        ) from err
