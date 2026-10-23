from dataclasses import dataclass
from typing import Any, Literal


@dataclass
class ExecutorResultDTO:
    """Bản báo cáo kết quả sau khi thực thi 1 Step nguyên tử"""

    status: Literal["SUCCESS", "FAILED"]

    duration_ms: float = 0.0

    error_code: str | None = None
    error_message: str | None = None
    extracted_data: Any | None = None
