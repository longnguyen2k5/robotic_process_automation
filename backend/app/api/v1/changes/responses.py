from __future__ import annotations

import datetime
from typing import Any
from pydantic import BaseModel, Field


class ChangeLastRunResponse(BaseModel):
    run_id: str
    workflow_id: str
    status: str
    started_at: datetime.datetime
    ended_at: datetime.datetime | None = None


class ChangeResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    blueprint_id: str
    inputs: dict[str, Any] = Field(default_factory=dict)
    options_override: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)
    created_at: datetime.datetime
    updated_at: datetime.datetime
    last_run: ChangeLastRunResponse | None = None


class ChangeListPaginationResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[ChangeResponse]


class BatchDispatchItemResponse(BaseModel):
    change_id: str
    change_name: str
    blueprint_id: str
    workflow_id: str | None = None
    run_name: str | None = None
    status: str = Field(..., description="DISPATCHED | FAILED")
    message: str | None = None
    error_message: str | None = None


class BatchDispatchResponse(BaseModel):
    total: int
    successful_count: int
    failed_count: int
    batch_id: str | None = None
    items: list[BatchDispatchItemResponse]
