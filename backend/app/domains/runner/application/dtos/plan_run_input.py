from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlanRunInput:
    """
    Input DTO cho BlueprintRunnerWorkflow.
    Dùng dataclass thuần túy (không Pydantic) để Temporal serialize an toàn.
    API layer chịu trách nhiệm chuyển PlanCreateRequest → PlanRunInput.
    """

    blueprint_id: str
    workflow_id: str
    inputs: dict[str, Any] = field(default_factory=dict)
    run_name: str | None = None
    change_id: str | None = None
    schedule_id: str | None = None
    batch_id: str | None = None
    triggered_by: str | None = None

