from __future__ import annotations

from pydantic import BaseModel, Field


class StepSymbolDTO(BaseModel):
    step_id: str
    type: str = "custom"
    description: str = ""
    required_vars: list[str] = Field(default_factory=list)


class ActionSymbolDTO(BaseModel):
    action_id: str
    description: str = ""
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
