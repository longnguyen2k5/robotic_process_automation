from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class SyncWorkflowRequestDTO:
    """Tham số đầu vào yêu cầu đồng bộ workflow từ Temporal sang Database."""

    workflow_id: str
    run_name: str | None = None
    triggered_by: str | None = None
    sync_mode: Literal["AUTO", "LIVE_SNAPSHOT", "FINAL_RESULT"] = "AUTO"


@dataclass
class SyncWorkflowResultDTO:
    """Kết quả phản hồi của thao tác đồng bộ lịch sử thực thi."""

    success: bool
    workflow_id: str
    status: str
    plan_run_id: str | None = None
    synced_actions_count: int = 0
    is_live_snapshot: bool = False
    error_message: str | None = None


@dataclass
class ExecutionHistoryFilterDTO:
    """Bộ lọc truy vấn danh sách lịch sử thực thi từ Database."""

    blueprint_id: str | None = None
    status: str | None = None
    workflow_id: str | None = None
    run_name: str | None = None
    change_id: str | None = None
    batch_id: str | None = None
    date_from: datetime.datetime | None = None
    date_to: datetime.datetime | None = None
    limit: int = 50
    offset: int = 0

