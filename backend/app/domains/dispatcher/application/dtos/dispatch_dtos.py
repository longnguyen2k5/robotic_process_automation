from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DispatchPlanCommand:
    """
    Command DTO chứa đầy đủ thông số cần thiết để kích hoạt một PlanRun.
    """

    blueprint_id: str
    run_name: str | None = None
    inputs: dict[str, Any] = field(default_factory=dict)
    options_override: Any | None = None
    triggered_by: str | None = None
    task_queue: str | None = None
    change_id: str | None = None
    schedule_id: str | None = None
    batch_id: str | None = None



@dataclass
class DispatchResultDTO:
    """
    DTO kết quả trả về sau khi dispatch workflow thành công.
    """

    workflow_id: str
    blueprint_id: str
    run_name: str | None = None
    status: str = "RUNNING"
    dispatched_at: datetime.datetime = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    message: str = "Workflow đã được kích hoạt thành công trên Temporal."
