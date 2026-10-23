from dataclasses import dataclass, field
from typing import Any, Literal

from backend.app.domains.runner.application.dtos.action_result_dto import (
    ActionResultDTO,
)


@dataclass
class PlanResultDTO:
    blueprint_id: str
    workflow_id: str

    status: Literal[
        "SUCCESS", "SUCCESS_VIA_FALLBACK", "FAILED", "ROLLED_BACK", "ROLLBACK_FAILED"
    ]

    failed_action_id: str | None = None
    error_message: str | None = None

    final_context: dict[str, Any] = field(default_factory=dict)

    total_duration_ms: float = 0.0

    # Lịch sử chi tiết để Frontend vẽ giao diện
    action_results: list[ActionResultDTO] = field(default_factory=list)
