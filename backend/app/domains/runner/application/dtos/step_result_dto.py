from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class StepIterationResultDTO:
    """[MICRO] Kết quả của một vòng lặp nguyên tử bên trong Step"""

    loop_index: int
    loop_item_repr: str  # Ví dụ: "url_01", "row_5"

    status: Literal["SUCCESS", "FAILED"]
    duration_ms: float = 0.0

    error_code: str | None = None
    error_message: str | None = None
    extracted_data: Any | None = None


@dataclass(frozen=True)
class StepResultDTO:
    """[MACRO] Bản báo cáo tổng quát của cả một Step"""

    # Định danh
    step_order: int
    step_id: str

    # Trạng thái tổng cục (Có bị failed_when ghi đè hay không)
    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    duration_ms: float = 0.0  # Tổng thời gian chạy của toàn bộ vòng lặp (nếu có)

    # CHI TIẾT VÒNG LẶP (Chỉ có giá trị nếu YAML khai báo 'loop')
    iterations: list[StepIterationResultDTO] | None = None

    # Kết quả gom nhóm (List nếu là vòng lặp, Single value nếu chạy bình thường)
    assigned_data: Any | None = None

    # Báo cáo lỗi cấp độ Macro (vd: "Vi phạm failed_when: len(data) < 5")
    error_code: str | None = None
    error_message: str | None = None
