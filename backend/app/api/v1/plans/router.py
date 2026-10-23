from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.dependencies.dispatcher import get_dispatcher_service
from backend.app.api.v1.plans.requests import PlanCreateRequest
from backend.app.api.v1.plans.responses import PlanDispatchResponse
from backend.app.domains.dispatcher.application.mappers.plan_run_input_mapper import (
    PlanRunInputMapper,
)
from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
    PlanDispatcherService,
)
from backend.app.domains.dispatcher.domain.exceptions import (
    InvalidPlanInputError,
    WorkflowDispatchError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/plans", tags=["Plans Dispatcher"])


@router.post(
    "/dispatch",
    response_model=PlanDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Kích hoạt thực thi một Blueprint Plan qua Temporal Workflow (Deprecated - Dùng /executions/dispatch)",
    deprecated=True,
    description="Nhận thông tin cấu hình Plan từ người dùng, sinh Workflow ID duy nhất, "
    "kích hoạt BlueprintRunnerWorkflow bất đồng bộ trên Temporal và lưu trạng thái khởi chạy ban đầu vào Database.",
)

async def dispatch_plan(
    request: PlanCreateRequest,
    dispatcher_service: PlanDispatcherService = Depends(get_dispatcher_service),
) -> PlanDispatchResponse:
    try:
        command = PlanRunInputMapper.from_request(
            request=request,
            triggered_by="api_user",
        )

        result_dto = await dispatcher_service.dispatch_plan(command)

        return PlanDispatchResponse(
            workflow_id=result_dto.workflow_id,
            blueprint_id=result_dto.blueprint_id,
            run_name=result_dto.run_name,
            status=result_dto.status,
            dispatched_at=result_dto.dispatched_at,
            message=result_dto.message,
        )

    except InvalidPlanInputError as err:
        logger.warning(f"⚠️ Dữ liệu đầu vào không hợp lệ: {err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except WorkflowDispatchError as err:
        logger.error(f"❌ Lỗi kích hoạt Temporal Workflow: {err}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi không xác định khi dispatch plan: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi kích hoạt plan: {err}",
        ) from err
