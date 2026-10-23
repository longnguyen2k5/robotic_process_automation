from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class FormFieldDefinition(BaseModel):
    name: str
    label: str
    type: str
    required: bool = True
    placeholder: str | None = None


class BlueprintInspectionResponse(BaseModel):
    blueprint_id: str
    form_fields: list[FormFieldDefinition] = Field(default_factory=list)


class ValidationResultResponse(BaseModel):
    is_valid: bool
    schema_type: str
    message: str
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class BlueprintListItemResponse(BaseModel):
    blueprint_id: str
    path: str
    description: str = ""
    inputs: list[str] = Field(default_factory=list)


class StepSymbolResponse(BaseModel):
    step_id: str
    type: str = "custom"
    description: str = ""
    required_vars: list[str] = Field(default_factory=list)


class ActionSymbolResponse(BaseModel):
    action_id: str
    description: str = ""
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)

