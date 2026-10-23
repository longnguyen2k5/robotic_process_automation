from __future__ import annotations

import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field



class ExecutionFilterQuery(BaseModel):
    """Query parameters cho việc lọc danh sách lịch sử thực thi."""

    blueprint_id: str | None = Field(None, description="Lọc theo mã Blueprint")
    status: str | None = Field(
        None,
        description="Lọc theo trạng thái (RUNNING, SUCCESS, FAILED, ROLLED_BACK...)",
    )
    workflow_id: str | None = Field(None, description="Lọc theo Temporal Workflow ID")
    run_name: str | None = Field(None, description="Lọc theo tên phiên chạy")
    date_from: datetime.datetime | None = Field(None, description="Lọc từ thời điểm")
    date_to: datetime.datetime | None = Field(None, description="Lọc đến thời điểm")
    page: int = Field(1, ge=1, description="Số trang (bắt đầu từ 1)")
    page_size: int = Field(50, ge=1, le=100, description="Số lượng bản ghi trên một trang")


class SyncExecutionRequest(BaseModel):
    """Payload yêu cầu đồng bộ thủ công từ Temporal sang PostgreSQL."""

    run_name: str | None = Field(None, description="Tên gợi nhớ của phiên chạy nếu có")
    triggered_by: str | None = Field(
        "api_manual_sync", description="Người hoặc hệ thống yêu cầu sync"
    )
    sync_mode: Literal["AUTO", "LIVE_SNAPSHOT", "FINAL_RESULT"] = Field(
        "AUTO",
        description="Chế độ sync: AUTO (tự nhận diện), LIVE_SNAPSHOT (lấy query realtime), FINAL_RESULT (lấy kết quả cuối)",
    )


class UnifiedDispatchRequest(BaseModel):
    """Payload kích hoạt thực thi kịch bản (Unified Dispatch)."""

    change_ids: list[str] = Field(
        default_factory=list,
        description="Danh sách ID kịch bản Change cần chạy (1 ID = đơn lẻ, nhiều ID = batch)",
    )
    blueprint_id: str | None = Field(
        None,
        description="Mã Blueprint nếu muốn chạy trực tiếp ad-hoc mà không qua Change",
    )
    inputs: dict[str, Any] = Field(
        default_factory=dict,
        description="Tham số đầu vào Intent nếu chạy trực tiếp Blueprint ad-hoc",
    )
    options_override: dict[str, Any] | None = Field(
        None,
        description="Cấu hình override (timeout, video...)",
    )
    dry_run: bool = Field(
        False,
        description="Chế độ chạy thử kiểm tra intent (chỉ áp dụng cho chạy đơn lẻ hoặc ad-hoc)",
    )
    run_name: str | None = Field(
        None,
        description="Tên gợi nhớ cho phiên chạy",
    )
    triggered_by: str = Field(
        "api_user",
        description="Người dùng hoặc hệ thống kích hoạt",
    )
    task_queue: str | None = Field(
        None,
        description="Temporal Task Queue chỉ định nếu có",
    )

