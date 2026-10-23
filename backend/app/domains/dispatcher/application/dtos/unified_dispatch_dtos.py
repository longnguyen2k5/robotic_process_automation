from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any


@dataclass
class UnifiedDispatchCommand:
    """Tham số đầu vào để kích hoạt thực thi (đơn lẻ, hàng loạt, hoặc ad-hoc)."""

    change_ids: list[str] = field(default_factory=list)
    blueprint_id: str | None = None
    inputs: dict[str, Any] = field(default_factory=dict)
    options_override: dict[str, Any] | None = None
    dry_run: bool = False
    run_name: str | None = None
    triggered_by: str = "api_user"
    task_queue: str | None = None


@dataclass
class DispatchItemResultDTO:
    """Kết quả kích hoạt của một kịch bản trong lượt dispatch."""

    change_id: str | None = None
    change_name: str | None = None
    blueprint_id: str = ""
    workflow_id: str | None = None
    run_name: str | None = None
    status: str = "RUNNING"
    dry_run: bool = False
    dispatched_at: datetime.datetime = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    message: str | None = None
    error_message: str | None = None


@dataclass
class UnifiedDispatchResultDTO:
    """Kết quả tổng thể của phiên dispatch."""

    total: int
    successful_count: int
    failed_count: int
    batch_id: str | None = None
    items: list[DispatchItemResultDTO] = field(default_factory=list)
