from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)


@dataclass
class WorkflowProgressDTO:
    """
    DTO chứa thông tin tiến độ thời gian thực của Workflow khi được truy vấn qua @workflow.query("get_progress").
    """

    workflow_id: str
    blueprint_id: str
    phase: Literal["NOT_STARTED", "INIT", "PROCESS", "ASSERTIONS", "END", "COMPLETED", "FAILED"]
    status: Literal[
        "PENDING",
        "RUNNING",
        "SUCCESS",
        "SUCCESS_VIA_FALLBACK",
        "FAILED",
        "ROLLED_BACK",
        "ROLLBACK_FAILED",
        "CANCELLED",
    ]
    current_node_name: str | None = None
    completed_nodes_count: int = 0
    total_nodes_count: int = 0
    progress_percent: float = 0.0
    elapsed_duration_ms: float = 0.0
    error_message: str | None = None


@dataclass
class WorkflowRuntimeStateDTO:
    """
    DTO chứa toàn bộ ảnh chụp nhanh trạng thái chạy của Workflow
    khi được truy vấn qua @workflow.query("get_runtime_state").
    """

    workflow_id: str
    blueprint_id: str
    status: str
    phase: str
    current_node_name: str | None = None
    progress_percent: float = 0.0
    total_nodes_count: int = 0
    completed_nodes_count: int = 0
    action_results: list[ActionResultDTO] = field(default_factory=list)
    context_snapshot: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None
