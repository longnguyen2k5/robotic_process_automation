from __future__ import annotations

import datetime
from pydantic import BaseModel, Field


class PlanDispatchResponse(BaseModel):
    """
    Response schema trả về cho người dùng khi kích hoạt Plan thành công.
    """

    workflow_id: str = Field(..., description="ID định danh của Temporal Workflow")
    blueprint_id: str = Field(..., description="Mã Blueprint thực thi")
    run_name: str | None = Field(None, description="Tên gợi nhớ của phiên chạy")
    status: str = Field("RUNNING", description="Trạng thái khởi tạo của workflow")
    dispatched_at: datetime.datetime = Field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc),
        description="Thời điểm kích hoạt",
    )
    message: str = Field(
        "Workflow đã được tiếp nhận và kích hoạt thành công trên Temporal.",
        description="Thông điệp phản hồi",
    )
