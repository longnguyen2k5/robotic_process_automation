from dataclasses import dataclass, field
from typing import Any

from backend.app.domains.compiler.application.dtos.parsed_step import (
    ParsedInterceptorDTO,
    ParsedStepDTO,
)
from backend.app.domains.compiler.domain.schemas.action import (
    ActionAssertion,
)
from backend.app.domains.compiler.domain.schemas.blueprint import (
    ExecutionOptions,
)


@dataclass
class ParsedActionDTO:
    action_id: str
    options: ExecutionOptions
    interceptors: list[ParsedInterceptorDTO] = field(default_factory=list)
    steps: list[ParsedStepDTO] = field(default_factory=list)
    assertions: list[ActionAssertion] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    mock_outputs: dict[str, Any] | None = None
