from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.dependencies.schedules import get_schedule_service
from backend.app.domains.schedules.application.dtos.schedule_dtos import (
    CreateScheduleRequest,
    ScheduleResponseDTO,
    ScheduleTriggerResultDTO,
    UpdateScheduleRequest,
)
from backend.app.domains.schedules.application.services.schedule_service import (
    ScheduleService,
)
from backend.app.domains.schedules.domain.exceptions import (
    InvalidScheduleError,
    ScheduleNotFoundError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/schedules", tags=["Temporal Schedules (Lập lịch & Hẹn giờ)"])


@router.post(
    "",
    response_model=ScheduleResponseDTO,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo mới một lịch trình hẹn giờ",
    description="Khởi tạo lịch trình chạy Blueprint/Change định kỳ (Cron/Interval) hoặc 1 lần (One-off) trên Temporal Server.",
)
async def create_schedule(
    request: CreateScheduleRequest,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponseDTO:
    try:
        return await service.create_schedule(request)
    except InvalidScheduleError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi tạo lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi tạo lịch trình: {err}",
        ) from err


@router.get(
    "",
    response_model=list[ScheduleResponseDTO],
    summary="Lấy danh sách các lịch trình",
    description="Lấy danh sách toàn bộ lịch trình hẹn giờ kèm trạng thái thực thi thời gian thực từ Temporal.",
)
async def list_schedules(
    change_id: str | None = Query(None, description="Lọc theo Change ID"),
    is_active: bool | None = Query(None, description="Lọc theo trạng thái Bật/Tắt"),
    page: int = Query(1, ge=1, description="Số trang"),
    page_size: int = Query(50, ge=1, le=100, description="Kích thước trang"),
    sync_temporal: bool = Query(True, description="Đồng bộ thông tin lần chạy tiếp theo từ Temporal"),
    service: ScheduleService = Depends(get_schedule_service),
) -> list[ScheduleResponseDTO]:
    try:
        offset = (page - 1) * page_size
        return await service.list_schedules(
            skip=offset,
            limit=page_size,
            change_id=change_id,
            is_active=is_active,
            sync_temporal=sync_temporal,
        )
    except Exception as err:
        logger.exception(f"Lỗi khi lấy danh sách lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi truy vấn lịch trình: {err}",
        ) from err


@router.get(
    "/{schedule_id}",
    response_model=ScheduleResponseDTO,
    summary="Xem chi tiết một lịch trình",
)
async def get_schedule(
    schedule_id: str,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponseDTO:
    try:
        return await service.get_schedule(schedule_id)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi lấy chi tiết lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: {err}",
        ) from err


@router.patch(
    "/{schedule_id}",
    response_model=ScheduleResponseDTO,
    summary="Cập nhật trạng thái hoặc thông tin lịch trình (RESTful)",
    description="Cho phép bật (is_active=true) hoặc tắt/tạm dừng (is_active=false) lịch trình.",
)
async def patch_schedule(
    schedule_id: str,
    request: UpdateScheduleRequest,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponseDTO:
    try:
        return await service.update_schedule(schedule_id=schedule_id, req=request)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi cập nhật lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi cập nhật lịch trình: {err}",
        ) from err


@router.post(
    "/{schedule_id}/pause",
    response_model=ScheduleResponseDTO,
    summary="Tạm dừng lịch trình (Tương thích ngược)",
    deprecated=True,
)
async def pause_schedule(
    schedule_id: str,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponseDTO:
    try:
        return await service.toggle_active(schedule_id=schedule_id, is_active=False)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi tạm dừng lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi tạm dừng lịch trình: {err}",
        ) from err


@router.post(
    "/{schedule_id}/unpause",
    response_model=ScheduleResponseDTO,
    summary="Kích hoạt lại lịch trình (Tương thích ngược)",
    deprecated=True,
)
async def unpause_schedule(
    schedule_id: str,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponseDTO:
    try:
        return await service.toggle_active(schedule_id=schedule_id, is_active=True)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi kích hoạt lại lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi kích hoạt lại lịch trình: {err}",
        ) from err



@router.post(
    "/{schedule_id}/trigger",
    response_model=ScheduleTriggerResultDTO,
    summary="Kích hoạt chạy ngay lập tức",
    description="Chạy kịch bản ngay lập tức ngoài lịch trình dự kiến.",
)
async def trigger_schedule(
    schedule_id: str,
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleTriggerResultDTO:
    try:
        return await service.trigger_now(schedule_id=schedule_id)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi kích hoạt chạy ngay lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi trigger lịch trình: {err}",
        ) from err


@router.delete(
    "/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa lịch trình",
    description="Xóa hoàn toàn lịch trình khỏi Temporal Server và Database.",
)
async def delete_schedule(
    schedule_id: str,
    service: ScheduleService = Depends(get_schedule_service),
) -> None:
    try:
        await service.delete_schedule(schedule_id=schedule_id)
    except ScheduleNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except Exception as err:
        logger.exception(f"Lỗi khi xóa lịch trình: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi xóa lịch trình: {err}",
        ) from err
