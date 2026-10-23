from typing import Any, Literal

from backend.app.domains.compiler.application.expression_validator import (
    ExpressionValidator,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ==========================================
# 1. CẤU HÌNH CẤP ĐỘ THỰC THI (Dùng cho Action/Step)
# ==========================================
class ExecutionOptions(BaseModel):
    """Những cấu hình mà tầng Runner Executor cần để chạy web/desktop app"""

    model_config = ConfigDict(extra="forbid")

    screenshot_level: Literal["none", "on_fail", "on_action_end"] = Field("on_fail")
    record_video: Literal["none", "always", "retain-on-failure"] = Field(
        default="retain-on-failure",
        description="Chính sách quay video màn hình: 'none', 'always', 'retain-on-failure'",
    )
    step_delay_ms: int = Field(0)
    dry_run: bool = Field(False)


# ==========================================
# 2. CẤU HÌNH CẤP ĐỘ ĐIỀU PHỐI (Dùng riêng cho Blueprint)
# ==========================================
class BlueprintOptions(ExecutionOptions):  # Kế thừa toàn bộ cấu hình thực thi
    """Cấu hình macro dành riêng cho tầng quản lý quy trình"""

    max_retries: int = Field(0, ge=0, le=5)
    global_timeout_ms: int = Field(30000)


class BlueprintClassification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    department: str = Field(
        default="GENERAL",
        description="Nếu không điền, mặc định kịch bản thuộc về nhóm chung.",
    )

    sensitivity_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = Field(
        default="LOW"  # Mặc định là an toàn
    )

    compliance_tags: list[str] = Field(
        default_factory=list  # Mặc định không có tag tuân thủ nào
    )


class ErrorStrategy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_error: Literal["STOP", "ROLLBACK", "IGNORE"] = Field(default="STOP")
    system_error: Literal["STOP", "FALLBACK"] = Field(default="STOP")


class CompensateConfig(BaseModel):
    """Cấu hình chi tiết cho kịch bản bù trừ (dọn rác)"""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(
        ..., description="Tên định danh của action dọn dẹp trong kịch bản"
    )
    action_id: str = Field(
        ..., description="ID của Action dọn dẹp (Vd: actions/ACT_CANCEL)"
    )
    data_mapping: dict[str, Any] = Field(
        default_factory=dict,
        description="Truyền biến vào cho kịch bản dọn dẹp (vd: order_id: '{{ outputs.create_order.id }}')",
    )
    options: ExecutionOptions | None = Field(None)

    @field_validator("name")
    def validate_name(cls, v: str) -> str:
        return ExpressionValidator.validate_identifier(v, "Tên bước compensate")

    @field_validator("data_mapping")
    def validate_data_mapping(cls, v: dict[str, Any]) -> dict[str, Any]:
        ExpressionValidator.extract_and_validate_template_string(
            v, "Compensate data_mapping"
        )
        return v


class BlueprintActionStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Tên định danh của action trong kịch bản")
    action_id: str = Field(
        ...,
        description="Đường dẫn trỏ đến file Action YAML mà bước này thực thi",
    )
    stage: int | None = Field(None, description="Sử dụng để đánh dấu theo nhánh logic")
    data_mapping: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Ánh xạ dữ liệu đầu vào cho Action theo chiều 'action_input: {{ global_context_source }}'. "
            "Key là tên trường input của Action được gọi. Value là biểu thức template trích xuất dữ liệu "
            "từ global_context của Blueprint (Vd: customer_name: '{{ inputs.customer_name }}' hoặc "
            "token: '{{ outputs.login_step.auth_token }}')."
        ),
    )

    when: list[str] | None = Field(
        None,
        description="Điều kiện chạy Action này. Nếu False -> SKIPPED. Vd: ['inputs.role == \"admin\"']",
    )

    on_error: ErrorStrategy = Field(
        default_factory=ErrorStrategy,
        description="Cách xử lý khi Action này bị lỗi. Vd: business_error=ROLLBACK, system_error=FALLBACK",
    )

    rollback_behavior: Literal["SKIP", "COMPENSATE", "FATAL_BARRIER"] = Field(
        default="SKIP",
        description=(
            "Khi Blueprint bị lỗi ở bước sau và đang quay ngược lại (Rollback):\n"
            "- SKIP: Bước này không cần dọn rác, cứ lùi tiếp qua nó.\n"
            "- COMPENSATE: Dừng lại gọi action trong `compensate` để dọn rác.\n"
            "- FATAL_BARRIER: Chạm vào đây là nổ! (Do hành động này không thể vãn hồi, vd: Đã ck ngân hàng)."
        ),
    )
    compensate: CompensateConfig | None = Field(
        None,
        description="Cấu hình Action dùng để dọn dẹp khi rollback",
    )

    options: ExecutionOptions | None = Field(
        None, description="Tùy chọn ghi đè cho action này"
    )

    @field_validator("name")
    def validate_name(cls, v: str) -> str:
        return ExpressionValidator.validate_identifier(
            v, "Tên bước Action trong Blueprint"
        )

    @field_validator("when")
    def validate_when(cls, v: list[str] | None) -> list[str] | None:
        if v:
            ExpressionValidator.validate_expression_list(v, "Điều kiện when")
        return v

    @field_validator("data_mapping")
    def validate_data_mapping(cls, v: dict[str, Any]) -> dict[str, Any]:
        ExpressionValidator.extract_and_validate_template_string(
            v, "ActionStep data_mapping"
        )
        return v


class BlueprintAssertion(BaseModel):
    that: list[str] = Field(..., description="Danh sách biểu thức kiểm tra tổng thể")
    fail_msg: str | None = Field(None)

    @field_validator("that")
    def validate_that(cls, v: list[str]) -> list[str]:
        ExpressionValidator.validate_expression_list(
            v, "Biểu thức kiểm tra Blueprint assertion"
        )
        return v


class BlueprintActions(BaseModel):
    init: list[BlueprintActionStep] = Field(
        default_factory=list,
        description="Danh sách các bước khởi tạo trước khi thực hiện các action chính",
    )
    process: list[BlueprintActionStep] = Field(
        ...,
        min_length=1,
        description="Danh sách các bước thực hiện chính của Blueprint",
    )
    end: list[BlueprintActionStep] = Field(
        default_factory=list,
        description="Danh sách các bước dọn dẹp sau khi thực hiện xong các action chính",
    )

    @model_validator(mode="after")
    def validate_unique_step_names(self) -> "BlueprintActions":
        """Đảm bảo tất cả các bước (init, process, end, compensate) trong Blueprint không bị trùng tên."""
        seen_names: dict[str, str] = {}

        def register_step(step: BlueprintActionStep, section: str):
            if step.name in seen_names:
                raise ValueError(
                    f"❌ LỖI TRÙNG TÊN BƯỚC: Tên bước '{step.name}' trong '{section}' "
                    f"đã bị trùng lặp với bước tại '{seen_names[step.name]}'. "
                    f"Tất cả các bước trong một Blueprint bắt buộc phải có tên định danh duy nhất."
                )
            seen_names[step.name] = f"actions.{section}"

            if step.compensate:
                comp_name = step.compensate.name
                if comp_name in seen_names:
                    raise ValueError(
                        f"❌ LỖI TRÙNG TÊN BƯỚC: Tên bước bù trừ compensate '{comp_name}' "
                        f"(của bước '{step.name}') đã bị trùng lặp với bước tại '{seen_names[comp_name]}'. "
                        f"Tất cả các bước trong một Blueprint bắt buộc phải có tên định danh duy nhất."
                    )
                seen_names[comp_name] = f"actions.{section}.{step.name}.compensate"

        for s in self.init:
            register_step(s, "init")
        for s in self.process:
            register_step(s, "process")
        for s in self.end:
            register_step(s, "end")

        return self


class BlueprintSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    blueprint_id: str = Field(...)
    description: str | None = Field(None)

    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)

    classification: BlueprintClassification = Field(...)
    options: BlueprintOptions = Field(default_factory=BlueprintOptions)

    fallback_blueprint_id: str | None = Field(
        None,
        description="Blueprint này sẽ được gọi khi Blueprint chính bị sập (Saga/Circuit Breaker). Nếu không điền, Blueprint sẽ dừng hẳn.",
    )

    actions: BlueprintActions = Field(
        ..., description="Danh sách các bước thực thi của Blueprint"
    )
    assertions: list[BlueprintAssertion] = Field(default_factory=list)

    @field_validator("inputs", "outputs")
    def validate_variable_names(cls, v: list[str], info) -> list[str]:
        field_label = f"Biến {info.field_name}"
        for var_name in v:
            ExpressionValidator.validate_identifier(var_name, field_label)
        return v
