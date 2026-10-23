from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ChangeCreateRequest(BaseModel):
    name: str = Field(
        ..., min_length=1, max_length=255, description="Tên gợi nhớ của kịch bản Change"
    )
    blueprint_id: str = Field(
        ..., min_length=1, description="Đường dẫn Blueprint YAML"
    )
    inputs: dict[str, Any] = Field(
        default_factory=dict, description="Các tham số Intent đầu vào đã điền"
    )
    description: str | None = Field(None, description="Mô tả chi tiết kịch bản")
    options_override: dict[str, Any] | None = Field(
        None, description="Cấu hình override (video, options) nếu có"
    )
    tags: list[str] = Field(
        default_factory=list, description="Danh sách nhãn phân loại"
    )


class ChangeUpdateRequest(BaseModel):
    name: str | None = Field(
        None, min_length=1, max_length=255, description="Tên gợi nhớ mới"
    )
    description: str | None = Field(None, description="Mô tả mới")
    inputs: dict[str, Any] | None = Field(
        None, description="Các tham số Intent đầu vào mới"
    )
    options_override: dict[str, Any] | None = Field(
        None, description="Cấu hình override mới"
    )
    tags: list[str] | None = Field(None, description="Danh sách nhãn phân loại mới")


class ChangeBatchDispatchRequest(BaseModel):
    change_ids: list[str] = Field(
        ..., min_length=1, description="Danh sách ID các Change cần kích hoạt"
    )
    triggered_by: str = Field("api_user", description="Người hoặc tiến trình kích hoạt")
