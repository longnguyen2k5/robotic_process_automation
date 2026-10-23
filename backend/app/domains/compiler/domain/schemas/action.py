from typing import Any

from backend.app.domains.compiler.application.expression_validator import (
    ExpressionValidator,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LoopControl(BaseModel):
    """Bộ điều khiển chi tiết cho vòng lặp (Chuẩn Ansible)"""

    model_config = ConfigDict(extra="forbid")

    loop_var: str = Field(
        default="item",
        description="Đổi tên biến đại diện cho từng phần tử (Mặc định: 'item')",
    )
    index_var: str = Field(
        default="loop_index",
        description="Đổi tên biến đếm số thứ tự (Mặc định: 'loop_index')",
    )
    result_var: str = Field(
        default="item_result",
        description="Đổi tên biến chứa kết quả của vòng lặp hiện tại (dùng cho 'until'). Mặc định: 'item_result'",
    )

    # --- RPA ĐẶC QUYỀN (Mở rộng cực hay nhờ có Object riêng) ---
    delay: int = Field(
        default=0,
        description="Thời gian nghỉ (mili-giây) GIỮA các vòng lặp để tránh bị web block.",
    )
    until: list[str] | None = Field(
        None,
        description="Điều kiện để DỪNG vòng lặp. VD: ['btn_next_is_hidden == True']",
    )
    retries: int | None = Field(
        default=None,
        description="Giới hạn số vòng lặp tối đa (Fail-safe chống lặp vô hạn).",
    )

    @field_validator("loop_var", "index_var", "result_var")
    def validate_control_vars(cls, v: str, info) -> str:
        return ExpressionValidator.validate_identifier(
            v, f"Biến điều khiển vòng lặp {info.field_name}"
        )

    @field_validator("until")
    def validate_until_expressions(cls, v: list[str] | None) -> list[str] | None:
        if v:
            ExpressionValidator.validate_expression_list(
                v, "Biểu thức điều kiện dừng until"
            )
        return v


class ActionStep(BaseModel):
    step_order: int = Field(..., description="Thứ tự thực hiện của bước trong Action")
    step_id: str = Field(
        ..., description="Đường dẫn trỏ đến file Step nguyên tử (vd: 'steps/STEP_GOTO')"
    )
    with_vars: dict[str, str] = Field(
        default_factory=dict,
        alias="with",
        description="Các biến được truyền vào Step (vd: {'url': 'https://example.com'})",
    )
    assign_to: str | None = Field(
        None, description="Tên biến để lưu kết quả cào được (nếu Step trả về data)"
    )

    register_with: str | None = Field(
        None,
        alias="register",
        description="Lấy Đầy Đủ: Lưu TOÀN BỘ object kết quả (status, error_code, error_message, data) vào một biến định danh.",
    )

    is_commit: bool = Field(
        default=False,
        description="Đánh dấu bước này là Điểm chốt (Point of No Return) để kích hoạt Saga Rollback.",
    )
    when: list[str] | None = Field(
        None,
        description="Điều kiện thực thi (Logic AND). Nếu trả về False, Step sẽ bị SKIPPED. Vd: ['has_discount == True']",
    )

    failed_when: list[str] | None = Field(
        None,
        description="Danh sách biểu thức ghi đè lỗi. Vd: ['\"Timeout\" in step_error']",
    )

    loop: str | list[Any] | None = Field(
        default=None,
        description="Mảng hoặc biểu thức (Jinja/Python) lấy ra mảng để lặp.",
    )

    loop_control: LoopControl = Field(
        default_factory=LoopControl,
        description="Bộ điều khiển tinh chỉnh vòng lặp (Tên biến, index, thời gian nghỉ...)",
    )

    @field_validator("step_id")
    def prevent_path_traversal(cls, v: str) -> str:
        v = v.replace("\\", "/")
        if ".." in v:
            raise ValueError(
                "❌ CẢNH BÁO BẢO MẬT: step_id không được chứa '..' để lùi thư mục."
            )
        if v.startswith(("/", "\\")):
            raise ValueError(
                "❌ step_id phải là đường dẫn tương đối, không được bắt đầu bằng dấu gạch chéo."
            )
        return v

    @field_validator("assign_to")
    def validate_assign_to(cls, v: str | None) -> str | None:
        if v:
            if "." in v:
                raise ValueError(
                    f"❌ LỖI TỪ VỰNG: assign_to '{v}' không được chứa dấu chấm (.). "
                    f"Tầng Action chỉ dùng biến cục bộ (Local Scope). "
                    f"Việc gắn Namespace sẽ do Blueprint tự động xử lý!"
                )
            ExpressionValidator.validate_identifier(v, "Biến assign_to")
        return v

    @field_validator("register_with")
    def validate_register_with(cls, v: str | None) -> str | None:
        if v:
            ExpressionValidator.validate_identifier(v, "Biến register")
        return v

    @field_validator("when")
    def validate_when(cls, v: list[str] | None) -> list[str] | None:
        if v:
            ExpressionValidator.validate_expression_list(
                v, "Điều kiện when của ActionStep"
            )
        return v

    @field_validator("failed_when")
    def validate_failed_when(cls, v: list[str] | None) -> list[str] | None:
        if v:
            ExpressionValidator.validate_expression_list(
                v, "Biểu thức failed_when của ActionStep"
            )
        return v

    @field_validator("loop")
    def validate_loop(cls, v: str | list[Any] | None) -> str | list[Any] | None:
        if isinstance(v, str):
            ExpressionValidator.validate_expression(v, "Biểu thức lặp loop")
        return v

    @field_validator("with_vars")
    def validate_with_vars(cls, v: dict[str, str]) -> dict[str, str]:
        ExpressionValidator.extract_and_validate_template_string(
            v, "with_vars template"
        )
        return v


class ActionInterceptor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(
        ...,
        description="Đường dẫn trỏ đến file cấu hình InterceptorStep (VD: 'steps/close_popup.json')",
    )
    with_vars: dict[str, str] = Field(
        default_factory=dict,
        alias="with",
        description="Truyền biến động vào Interceptor (VD: truyền loại quảng cáo cần đóng)",
    )

    @field_validator("step_id")
    def prevent_path_traversal(cls, v: str) -> str:
        v = v.replace("\\", "/")
        if ".." in v or v.startswith("/"):
            raise ValueError("❌ step_id phải là đường dẫn tương đối an toàn.")
        return v


class ActionAssertion(BaseModel):
    # 'that' nhận một danh sách các biểu thức logic. TẤT CẢ phải trả về True.
    that: list[str] = Field(
        ...,
        description="Danh sách các biểu thức (Jinja2/Python syntax). Vd: ['so_du > 0', 'status == \"OK\"']",
    )
    fail_msg: str | None = Field(
        None, description="Báo lỗi tùy chỉnh nếu biểu thức trả về False."
    )

    @field_validator("that")
    def validate_that(cls, v: list[str]) -> list[str]:
        ExpressionValidator.validate_expression_list(
            v, "Biểu thức Action assertion"
        )
        return v


class ActionSchema(BaseModel):
    action_id: str = Field(
        ..., description="ID định danh duy nhất của Action để ghi Log"
    )
    description: str | None = Field(None, description="Mô tả Action")
    inputs: list[str] = Field(
        default_factory=list,
        description="Danh sách tên biến đầu vào của Action (vd: ['url', 'username'])",
    )
    outputs: list[str] = Field(
        default_factory=list,
        description="Danh sách tên biến xuất ra ngoài của Action để các bước khác có thể dùng",
    )
    mock_outputs: dict[str, Any] | None = Field(
        default=None,
        description="Dữ liệu giả lập cho dry-run. Bắt buộc nếu Action trả về outputs sinh ra từ bước is_commit trở đi.",
    )

    interceptors: list[ActionInterceptor] = Field(
        default_factory=list,
        description="Danh sách bẫy ngầm. Sẽ được kích hoạt trước khi luồng chính bắt đầu.",
    )

    steps: list[ActionStep] = Field(
        ...,
        min_length=1,
        description="Danh sách các bước thực thi nguyên tử (Ít nhất phải có 1 bước)",
    )

    assertions: list[ActionAssertion] = Field(
        default_factory=list,
        description="Tòa án phán xét sự thành công của Action dựa trên global_context",
    )

    @field_validator("inputs", "outputs")
    def validate_variable_names(cls, v: list[str], info) -> list[str]:
        field_label = f"Biến {info.field_name}"
        for var_name in v:
            ExpressionValidator.validate_identifier(var_name, field_label)
        return v

    @field_validator("steps")
    def validate_single_commit_point(cls, steps: list[ActionStep]) -> list[ActionStep]:
        commit_steps = [s for s in steps if s.is_commit]
        if len(commit_steps) > 1:
            raise ValueError(
                f"❌ LỖI THIẾT KẾ: Một Action chỉ được phép có duy nhất 1 điểm Commit (is_commit = true). "
                f"step_order: {[s.step_order for s in commit_steps]}"
            )
        return steps

    @model_validator(mode="after")
    def validate_mock_outputs_for_dry_run(self) -> "ActionSchema":
        # 1. Tìm vị trí của bước is_commit = True
        commit_index = -1
        for i, step in enumerate(self.steps):
            if step.is_commit:
                commit_index = i
                break
        
        if commit_index != -1:
            # 2. Khi dry-run, bước is_commit và TOÀN BỘ các bước sau đó sẽ bị skip.
            skipped_vars = set()
            for step in self.steps[commit_index:]:
                if step.assign_to:
                    skipped_vars.add(step.assign_to)
                if step.register_with:
                    skipped_vars.add(step.register_with)
            
            # 3. Đối chiếu với outputs
            unresolved_outputs = skipped_vars.intersection(set(self.outputs))
            
            if unresolved_outputs:
                if self.mock_outputs is None:
                    raise ValueError(
                        f"❌ Lỗi thiết kế: Action hứa hẹn trả về outputs {unresolved_outputs}, "
                        f"nhưng chúng được sinh ra tại hoặc sau bước is_commit. "
                        f"BẮT BUỘC phải cung cấp giá trị trong 'mock_outputs' để phục vụ dry-run."
                    )
                
                missing_mocks = unresolved_outputs - set(self.mock_outputs.keys())
                if missing_mocks:
                    raise ValueError(
                        f"❌ Lỗi thiết kế: 'mock_outputs' còn thiếu các biến: {missing_mocks}. "
                        f"Hãy bổ sung để dry-run không bị sụp đổ."
                    )
        return self
