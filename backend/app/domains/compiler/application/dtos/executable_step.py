from dataclasses import dataclass
from typing import Any

from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import (
    WebTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    StepSchema,
)


@dataclass
class ExecutableStepDTO:
    """
    DTO đại diện cho một Step đã được JIT compile & validate hoàn chỉnh để Runner / Executor thực thi.
    - step: Instance Pydantic của StepSchema (đã được nội suy và validate qua schema).
    - resolved_target: AppTarget hoặc WebTarget đã được JIT compile và validate.
    - resolved_launch_config: AppLaunchConfig đã được JIT compile và validate (dành cho AppLaunchStep).
    """

    step: StepSchema
    resolved_target: AppTarget | WebTarget | None = None
    resolved_launch_config: AppLaunchConfig | None = None

    @property
    def type(self) -> str:
        return self.step.type

    @property
    def step_id(self) -> str:
        return self.step.step_id

    @property
    def scope(self) -> str:
        return getattr(self.step, "scope", "")

    @property
    def assign_scope(self) -> str:
        return getattr(self.step, "assign_scope", "")

    def __getattr__(self, name: str) -> Any:
        return getattr(self.step, name)
