from typing import Annotated

from pydantic import Field

from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppClearStep,
    AppClickStep,
    AppExtractStep,
    AppFillStep,
    AppHoverStep,
    AppKeyPressStep,
    AppLaunchStep,
    AppStepSchema,
    AppUIStepBase,
    AppWaitForElementStep,
    WaitForWindowStep,
)
from backend.app.domains.compiler.domain.schemas.steps.common.common_steps import (
    BaseStep,
    ClipboardStep,
    ForceInteractionMixin,
    SleepStep,
    TimeoutMixin,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_steps import (
    AttachWebStep,
    ClickStep,
    DialogStep,
    ExtractListStep,
    ExtractStateStep,
    ExtractStateTarget,
    ExtractStep,
    ExtractTarget,
    FillStep,
    GobackStep,
    GotoStep,
    HoverStep,
    InterceptorStep,
    KeyPressStep,
    SelectStep,
    WaitForElementStep,
    WaitForTabStep,
    WaitForUrlStep,
    WebStepSchema,
    WebUIStepBase,
)

# ==========================================
# ROOT SCHEMA (Hợp nhất Web + App + Common)
# ==========================================

StepSchema = Annotated[
    # Web Steps
    GotoStep
    | SleepStep
    | GobackStep
    | WaitForUrlStep
    | WaitForTabStep
    | AttachWebStep
    | ClickStep
    | HoverStep
    | FillStep
    | SelectStep
    | ExtractStep
    | ExtractListStep
    | KeyPressStep
    | WaitForElementStep
    | ExtractStateStep
    | ClipboardStep
    | DialogStep
    | InterceptorStep
    # App Steps
    | AppLaunchStep
    | WaitForWindowStep
    | AppClickStep
    | AppHoverStep
    | AppFillStep
    | AppClearStep
    | AppKeyPressStep
    | AppWaitForElementStep
    | AppExtractStep,
    Field(discriminator="type"),
]

__all__ = [
    # Base & Mixins
    "BaseStep",
    "TimeoutMixin",
    "ForceInteractionMixin",
    "WebUIStepBase",
    "AppUIStepBase",
    # Common Steps
    "SleepStep",
    "ClipboardStep",
    # Web Steps
    "GotoStep",
    "GobackStep",
    "WaitForUrlStep",
    "WaitForTabStep",
    "AttachWebStep",
    "ClickStep",
    "HoverStep",
    "FillStep",
    "SelectStep",
    "KeyPressStep",
    "ExtractTarget",
    "ExtractStep",
    "ExtractListStep",
    "WaitForElementStep",
    "ExtractStateTarget",
    "ExtractStateStep",
    "DialogStep",
    "InterceptorStep",
    "WebStepSchema",
    # App Steps
    "AppLaunchStep",
    "WaitForWindowStep",
    "AppClickStep",
    "AppHoverStep",
    "AppFillStep",
    "AppClearStep",
    "AppKeyPressStep",
    "AppWaitForElementStep",
    "AppExtractStep",
    "AppStepSchema",
    # Root Schema
    "StepSchema",
]

