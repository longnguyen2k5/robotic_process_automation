# backend/app/domains/runner/application/dtos/action_result_dto.py
from dataclasses import dataclass, field
from typing import Any, Literal

from backend.app.domains.runner.application.dtos.step_result_dto import StepResultDTO


@dataclass(frozen=True)
class ActionResultDTO:
    # --- 1. Định danh tương quan giữa Blueprint & Action ---
    action_name: str  # 'name' định danh từ BlueprintActionStep
    action_id: str  # Đường dẫn file Action YAML
    status: Literal["SUCCESS", "FAILED", "SKIPPED"]  # Đã bổ sung SKIPPED cho cờ 'when'

    # --- 2. Điều hướng luồng Temporal Workflow (Saga / Circuit Breaker) ---
    error_type: Literal["BUSINESS", "SYSTEM"] | None = None
    error_code: str | None = None
    error_message: str | None = None
    outputs: dict[str, Any] = field(default_factory=dict)

    # Đánh dấu Action đã vượt qua điểm chốt chưa (để Workflow quyết định có chạy Compensate không)
    has_crossed_commit_point: bool = False

    # --- 3. Dữ liệu báo cáo Frontend UI ---
    duration_ms: float = 0.0
    # Chuẩn hóa về StepResultDTO (chứa cấu trúc cây Macro/Micro)
    step_results: list[StepResultDTO] = field(default_factory=list)

    # --- 4. Bằng chứng kiểm toán (Audit Artifacts) ---
    screenshot_url: str | None = None  # Ảnh chụp màn hình khi FAILED hoặc kết thúc
    video_url: str | None = None  # Link tải/xem video audit mp4/webm
