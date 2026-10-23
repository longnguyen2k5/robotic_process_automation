from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LoopControlDTO:
    """Phiên bản DTO thuần túy của LoopControl để Temporal Deserialize an toàn"""

    loop_var: str = "item"
    index_var: str = "loop_index"
    result_var: str = "item_result"
    delay: int = 0
    until: list[str] | None = None
    retries: int | None = None


@dataclass
class ParsedStepDTO:
    """Được tạo ra bởi RPACompiler. Chứa dữ liệu gốc, chờ được dịch JIT."""

    step_order: int
    step_id: str

    raw_step_dict: dict[str, Any]

    raw_with_vars: dict[str, str] = field(default_factory=dict)
    is_commit: bool = False
    assign_to: str | None = None
    register_with: str | None = None

    when: list[str] | None = None
    failed_when: list[str] | None = None

    loop: str | list[Any] | None = None
    loop_control: LoopControlDTO = field(default_factory=LoopControlDTO)

    raw_target_dict: dict[str, Any] | None = None
    raw_launch_config_dict: dict[str, Any] | None = None


@dataclass
class ParsedInterceptorDTO:
    step_id: str
    raw_step_dict: dict[str, Any]
    raw_with_vars: dict[str, str] = field(default_factory=dict)
    raw_target_dict: dict[str, Any] | None = None
