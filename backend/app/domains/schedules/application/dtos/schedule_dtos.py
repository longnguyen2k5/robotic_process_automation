from __future__ import annotations

import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CreateScheduleRequest(BaseModel):
    """Payload tạo mới một lịch trình hẹn giờ chạy Blueprint/Change."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1, max_length=255, description="Tên gợi nhớ của lịch trình")
    description: str | None = Field(None, description="Mô tả chi tiết mục đích lịch trình")
    blueprint_id: str = Field(..., min_length=1, description="Định danh Blueprint YAML cần chạy")
    change_id: str | None = Field(None, description="ID của Change liên kết (nếu có)")
    inputs: dict[str, Any] = Field(default_factory=dict, description="Các tham số đầu vào cho kịch bản")
    options_override: dict[str, Any] | None = Field(None, description="Cấu hình override (video, timeout...)")
    task_queue: str | None = Field(None, description="Queue chỉ định thực thi (mặc định lấy queue hệ thống)")
    schedule_type: Literal["CRON", "INTERVAL", "ONE_OFF"] = Field(
        default="CRON", description="Loại lịch trình: CRON (theo giờ/ngày), INTERVAL (theo chu kỳ giây), ONE_OFF (1 lần)"
    )
    cron_expression: str | None = Field(
        None, description="Biểu thức cron tiêu chuẩn (vd: '0 8 * * *' hoặc '*/15 * * * *')"
    )
    interval_seconds: int | None = Field(
        None, ge=10, description="Số giây lặp lại nếu chọn INTERVAL (tối thiểu 10 giây)"
    )
    one_off_target_time: datetime.datetime | None = Field(
        None, description="Mốc thời gian chạy cụ thể nếu chọn ONE_OFF"
    )
    overlap_policy: Literal["SKIP", "BUFFER_ONE", "CANCEL_OTHER"] = Field(
        default="BUFFER_ONE",
        description="Chính sách xử lý khi đến giờ chạy mà máy đang bận hoặc lần trước chưa xong",
    )
    is_active: bool = Field(default=True, description="Kích hoạt lịch trình ngay sau khi tạo")


class UpdateScheduleRequest(BaseModel):
    """Payload cập nhật thông tin lịch trình."""

    model_config = ConfigDict(extra="ignore")

    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    inputs: dict[str, Any] | None = None
    options_override: dict[str, Any] | None = None
    schedule_type: Literal["CRON", "INTERVAL", "ONE_OFF"] | None = None
    cron_expression: str | None = None
    interval_seconds: int | None = Field(None, ge=10)
    one_off_target_time: datetime.datetime | None = None
    overlap_policy: Literal["SKIP", "BUFFER_ONE", "CANCEL_OTHER"] | None = None
    is_active: bool | None = None


class ScheduleResponseDTO(BaseModel):
    """DTO dữ liệu chi tiết của một lịch trình trả về cho Frontend."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None = None
    blueprint_id: str
    change_id: str | None = None
    change_name: str | None = None
    inputs: dict[str, Any] = Field(default_factory=dict)
    options_override: dict[str, Any] | None = None
    task_queue: str
    temporal_schedule_id: str
    schedule_type: str
    cron_expression: str | None = None
    interval_seconds: int | None = None
    one_off_target_time: datetime.datetime | None = None
    overlap_policy: str
    is_active: bool
    last_run_at: datetime.datetime | None = None
    next_run_at: datetime.datetime | None = None
    latest_workflow_id: str | None = None
    latest_run_status: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None



class ScheduleTriggerResultDTO(BaseModel):
    """Kết quả khi kích hoạt chạy tức thì (Trigger Now) một lịch trình."""

    schedule_id: str
    temporal_schedule_id: str
    workflow_id: str | None = None
    message: str
    triggered_at: datetime.datetime
