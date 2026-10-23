from typing import Any

from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintOptions,
)
from pydantic import BaseModel, Field


class PlanCreateRequest(BaseModel):
    blueprint_id: str = Field(...)
    run_name: str | None = Field(None)
    inputs: dict[str, Any] = Field(default_factory=dict)

    # Gom tất cả cấu hình cơ học (kể cả video) vào đây
    options_override: BlueprintOptions | None = Field(None)
