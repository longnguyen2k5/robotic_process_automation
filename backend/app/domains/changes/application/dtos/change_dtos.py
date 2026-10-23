from __future__ import annotations

import datetime
from typing import Any
from pydantic import BaseModel, Field


class CreateChangeDTO(BaseModel):
    name: str = Field(..., description="Tên gợi nhớ của kịch bản")
    blueprint_id: str = Field(..., description="Định danh Blueprint YAML")
    inputs: dict[str, Any] = Field(default_factory=dict, description="Các tham số Intent đầu vào")
    description: str | None = Field(None, description="Mô tả chi tiết")
    options_override: dict[str, Any] | None = Field(None, description="Cấu hình ghi đè (video, timeout...)")
    tags: list[str] = Field(default_factory=list, description="Nhãn phân loại")


class UpdateChangeDTO(BaseModel):
    name: str | None = Field(None, description="Tên gợi nhớ mới")
    description: str | None = Field(None, description="Mô tả mới")
    inputs: dict[str, Any] | None = Field(None, description="Các tham số Intent mới")
    options_override: dict[str, Any] | None = Field(None, description="Cấu hình ghi đè mới")
    tags: list[str] | None = Field(None, description="Nhãn phân loại mới")


class ChangeFilterDTO(BaseModel):
    blueprint_id: str | None = None
    search: str | None = None
    tag: str | None = None
    limit: int = 50
    offset: int = 0


class ChangeLastRunDTO(BaseModel):
    run_id: str
    workflow_id: str
    status: str
    started_at: datetime.datetime
    ended_at: datetime.datetime | None = None


class ChangeDetailDTO(BaseModel):
    id: str
    name: str
    description: str | None = None
    blueprint_id: str
    inputs: dict[str, Any] = Field(default_factory=dict)
    options_override: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)
    created_at: datetime.datetime
    updated_at: datetime.datetime
    last_run: ChangeLastRunDTO | None = None


class BatchDispatchResultItemDTO(BaseModel):
    change_id: str
    change_name: str
    blueprint_id: str
    workflow_id: str | None = None
    run_name: str | None = None
    status: str = Field(..., description="DISPATCHED | FAILED")
    message: str | None = None
    error_message: str | None = None


class BatchDispatchResultDTO(BaseModel):
    total: int
    successful_count: int
    failed_count: int
    batch_id: str | None = None
    items: list[BatchDispatchResultItemDTO]

