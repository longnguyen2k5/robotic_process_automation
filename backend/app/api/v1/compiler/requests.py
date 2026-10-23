from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ValidateBlueprintPayloadRequest(BaseModel):
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi YAML hoặc Dict của Blueprint")
    blueprint_id: str | None = Field(None, description="Đường dẫn tương đối nếu cần kiểm tra Cyclic Fallback")


class ValidateActionPayloadRequest(BaseModel):
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi YAML hoặc Dict của Action")


class ValidateStepPayloadRequest(BaseModel):
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi JSON hoặc Dict của Step")


class ValidateTargetPayloadRequest(BaseModel):
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi YAML/JSON hoặc Dict của Target")


class ValidateLaunchConfigPayloadRequest(BaseModel):
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi YAML/JSON hoặc Dict của Launch Config")
