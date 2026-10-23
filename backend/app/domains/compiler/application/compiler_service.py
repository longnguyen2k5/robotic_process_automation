from pydantic import TypeAdapter
from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_step import (
    ParsedInterceptorDTO,
    ParsedStepDTO,
)
from backend.app.domains.compiler.application.template_engine import (
    TemplateEngine,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    StepSchema,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import (
    WebTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_steps import (
    InterceptorStep,
    WebUIStepBase,
)

_WEB_UI_STEP_TYPES = {
    "click",
    "fill",
    "hover",
    "select",
    "keypress",
    "wait_for_element",
    "extract",
    "extract_list",
    "extract_state",
    "interceptor",
}


class RPACompiler:
    def __init__(self):
        self.step_adapter = TypeAdapter(StepSchema)

    def compile_step(
        self, parsed_step: ParsedStepDTO | ParsedInterceptorDTO, context: dict
    ) -> ExecutableStepDTO:
        """
        DỊCH JIT: Nhận vào một Step thô và bối cảnh hiện tại,
        trả ra một Step đã nội suy và validate sạch sẽ để chạy.
        """
        # 1. Nội suy biến môi trường của Action
        resolved_step_vars = TemplateEngine.inject_variables(
            parsed_step.raw_with_vars, context
        )

        merged_context = {**context, **resolved_step_vars}

        # 2. Nội suy cấu hình Step (click, fill, goto...)
        resolved_step_dict = TemplateEngine.inject_variables(
            parsed_step.raw_step_dict, merged_context
        )

        step_schema = self.step_adapter.validate_python(resolved_step_dict)

        # 3. JIT Dynamic Target Injection & Validation
        resolved_target = None
        raw_target = getattr(parsed_step, "raw_target_dict", None)
        if raw_target is not None:
            resolved_target_dict = TemplateEngine.inject_variables(
                raw_target, merged_context
            )
            step_type = resolved_step_dict.get("type", "")
            if (
                step_type in _WEB_UI_STEP_TYPES
                or isinstance(step_schema, (WebUIStepBase, InterceptorStep))
            ):
                resolved_target = WebTarget.model_validate(resolved_target_dict)
                step_schema.target = resolved_target
            else:
                resolved_target = AppTarget.model_validate(resolved_target_dict)

        # 4. JIT Dynamic LaunchConfig Injection & Validation
        resolved_launch_config = None
        raw_launch_cfg = getattr(parsed_step, "raw_launch_config_dict", None)
        if raw_launch_cfg is not None:
            resolved_launch_dict = TemplateEngine.inject_variables(
                raw_launch_cfg, merged_context
            )
            if (
                "config_id" not in resolved_launch_dict
                and "configId" not in resolved_launch_dict
            ):
                resolved_launch_dict["config_id"] = getattr(
                    step_schema, "launch_config", "app_launch_config"
                )
            resolved_launch_config = AppLaunchConfig.model_validate(
                resolved_launch_dict
            )

        return ExecutableStepDTO(
            step=step_schema,
            resolved_target=resolved_target,
            resolved_launch_config=resolved_launch_config,
        )

