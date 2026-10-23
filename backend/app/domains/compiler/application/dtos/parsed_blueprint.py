from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from backend.app.domains.compiler.application.dtos.parsed_action import (
    ParsedActionDTO,
)
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintClassification,
    BlueprintOptions,
    ErrorStrategy,
    ExecutionOptions,
)


@dataclass
class BlueprintAssertionDTO:
    that: list[str]
    fail_msg: str | None = None


@dataclass
class TerminalActionDTO:
    name: str
    action_id: str
    parsed_action: ParsedActionDTO
    stage: int | None = None
    data_mapping: dict[str, Any] = field(default_factory=dict)

    options_override: ExecutionOptions | None = None


@dataclass
class SystemClassification:
    requires_clipboard: bool


@dataclass
class ActionExecutionNode:
    """Đại diện cho 1 Nút trên biểu đồ thực thi của Celery Worker"""

    name: str
    action_id: str

    # 1. Payload cốt lõi đã được parse
    parsed_action: ParsedActionDTO
    stage: int | None = None

    # 2. Truyền tải dữ liệu
    data_mapping: dict[str, Any] = field(default_factory=dict)

    # 3. Logic rẽ nhánh (If)
    when: list[str] | None = None

    # 4. Cơ chế Saga (Chống lỗi)
    on_error: ErrorStrategy = field(default_factory=ErrorStrategy)
    # 4.1. Hành vi khi rollback
    rollback_behavior: Literal["SKIP", "COMPENSATE", "FATAL_BARRIER"] = "SKIP"
    # 5. Kịch bản bù trừ (Dọn dẹp)
    compensation_node: TerminalActionDTO | None = None

    # 6. Ghi đè cấu hình (Mức Action)
    options: ExecutionOptions | None = None


@dataclass
class ParsedBlueprintDTO:
    """Object hoàn chỉnh nằm trong RAM, nạp thẳng vào BlueprintRunner"""

    blueprint_id: str
    description: str | None

    # Metadata (Dành cho Logger, Audit, Security Check)
    classification: BlueprintClassification
    system_classification: SystemClassification
    options: BlueprintOptions

    # Giao thức I/O
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)

    # Lazy Loading - Optimizing for temporal
    fallback_blueprint_id: str | None = None
    init_nodes: list[ActionExecutionNode] = field(default_factory=list)
    process_nodes: list[ActionExecutionNode] = field(default_factory=list)
    end_nodes: list[ActionExecutionNode] = field(default_factory=list)

    assertions: list[BlueprintAssertionDTO] = field(default_factory=list)
