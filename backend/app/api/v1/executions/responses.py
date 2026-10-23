from __future__ import annotations

import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class StepIterationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    loop_index: int
    loop_item_repr: str
    status: str
    duration_ms: float = 0.0
    error_code: str | None = None
    error_message: str | None = None
    extracted_data: Any | None = None


class StepResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    step_order: int
    step_id: str
    status: str
    duration_ms: float = 0.0
    assigned_data: Any | None = None
    error_code: str | None = None
    error_message: str | None = None
    iterations: list[StepIterationResultResponse] = Field(default_factory=list)


class ActionResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    action_name: str
    action_id: str
    execution_order: int
    status: str
    error_type: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    outputs: dict[str, Any] | None = None
    has_crossed_commit_point: bool = False
    duration_ms: float = 0.0
    screenshot_url: str | None = None
    video_url: str | None = None
    step_results: list[StepResultResponse] = Field(default_factory=list)


class PlanRunListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    blueprint_id: str
    run_name: str | None = None
    status: str
    total_duration_ms: float = 0.0
    is_fallback: bool = False
    fallback_blueprint_id: str | None = None
    triggered_by: str | None = None
    change_id: str | None = None
    schedule_id: str | None = None
    batch_id: str | None = None
    started_at: datetime.datetime
    ended_at: datetime.datetime | None = None
    failed_action_id: str | None = None
    error_message: str | None = None


class PlanRunListPaginationResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[PlanRunListItemResponse]


class PlanRunDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    blueprint_id: str
    run_name: str | None = None
    status: str
    inputs: dict[str, Any] | None = None
    final_context: dict[str, Any] | None = None
    failed_action_id: str | None = None
    error_message: str | None = None
    total_duration_ms: float = 0.0
    is_fallback: bool = False
    fallback_blueprint_id: str | None = None
    triggered_by: str | None = None
    change_id: str | None = None
    schedule_id: str | None = None
    batch_id: str | None = None
    started_at: datetime.datetime
    ended_at: datetime.datetime | None = None
    action_results: list[ActionResultResponse] = Field(default_factory=list)


class WorkflowSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    plan_run_id: str | None = None
    query_type: str
    status: str | None = None
    current_node_name: str | None = None
    progress_percent: float | None = None
    context_snapshot: dict[str, Any] | None = None
    payload: dict[str, Any] | None = None
    queried_at: datetime.datetime


class SyncExecutionResponse(BaseModel):
    success: bool
    workflow_id: str
    status: str
    plan_run_id: str | None = None
    synced_actions_count: int = 0
    is_live_snapshot: bool = False
    error_message: str | None = None
    message: str = "Đồng bộ trạng thái workflow thành công."


class UnifiedDispatchItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    change_id: str | None = None
    change_name: str | None = None
    blueprint_id: str
    workflow_id: str | None = None
    run_name: str | None = None
    status: str
    dry_run: bool = False
    dispatched_at: datetime.datetime
    message: str | None = None
    error_message: str | None = None


class UnifiedDispatchResponse(BaseModel):
    total: int
    successful_count: int
    failed_count: int
    batch_id: str | None = None
    items: list[UnifiedDispatchItemResponse]

