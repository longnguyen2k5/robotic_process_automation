from typing import Literal

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

# 1. TỪ VỰNG MÃ LỖI CHUẨN HÓA (Đa nền tảng Web + Desktop + Vision)
ExecutorErrorCode = Literal[
    # --- Web Errors (Playwright) ---
    "PW_TIMEOUT",               # Hết thời gian chờ element trên Web
    "PW_CRASH",                 # Trình duyệt sập / Target context closed
    "PW_NETWORK_ERROR",         # Lỗi mạng / DNS / Không tải được URL

    # --- Desktop App Errors (Windows / UIA / Process) ---
    "APP_NOT_FOUND",            # Không tìm thấy file thực thi .exe
    "APP_LAUNCH_FAILED",        # Khởi động ứng dụng desktop thất bại
    "APP_HUNG",                 # Ứng dụng bị đơ/treo không phản hồi (IsHungAppWindow)
    "APP_CRASHED",              # Process bị thoát đột ngột (exit code != 0)
    "WINDOW_NOT_FOUND",         # Không tìm thấy cửa sổ (theo title/class/pid)
    "ELEMENT_NOT_FOUND",        # Không tìm thấy UI control (theo UIA path/automation_id/name)
    "ELEMENT_NOT_INTERACTABLE", # UI control bị disabled, read-only hoặc bị che khuất

    # --- Computer Vision / OCR Errors ---
    "VISION_TEMPLATE_NOT_FOUND", # Không tìm thấy ảnh mẫu trên màn hình (confidence thấp)
    "OCR_TEXT_NOT_FOUND",        # Không nhận diện được đoạn text cần tìm trên màn hình

    # --- Universal & Business Logic Errors ---
    "SCOPE_NOT_FOUND",          # Scope/Alias chưa được khởi tạo hoặc đã bị đóng
    "SCOPE_ALREADY_EXISTS",     # Scope/Alias đã tồn tại và đang trỏ tới thực thể khác
    "SCOPE_DOMAIN_MISMATCH",    # Scope thuộc domain khác (ví dụ Desktop dùng cho Web)
    "BROWSER_PROFILE_LOCKED",   # Profile trình duyệt đang bị chiếm giữ bởi cửa sổ khác
    "TIMEOUT",                  # Hết thời gian chờ chung
    "DIALOG_MISMATCH",          # Nội dung Dialog/Popup không khớp mong đợi
    "EXTRACT_FAILED",           # Không bóc tách được dữ liệu
    "CLIPBOARD_ERROR",          # Lỗi truy cập bộ nhớ đệm Clipboard
    "NO_EXECUTOR_FOUND",        # Không tìm thấy Executor phù hợp với step
    "UNKNOWN_ERROR",            # Lỗi chưa xác định
]


# 2. CUSTOM EXCEPTION
class ExecutorLogicError(Exception):
    def __init__(self, message: str, error_code: ExecutorErrorCode):
        super().__init__(message)
        self.error_code = error_code


# 3. BỘ PHÂN GIẢI LỖI TRUNG TÂM
class ErrorMapper:
    """Phân tích Exception từ các thư viện vật lý và ánh xạ về ExecutorErrorCode chuẩn hóa."""

    @staticmethod
    def get_error_code(e: Exception) -> ExecutorErrorCode:
        """Phân tích Exception và trả về Mã lỗi chuẩn hóa"""

        # Lỗi chủ động do Executor quăng ra
        if isinstance(e, ExecutorLogicError):
            return e.error_code

        # Lỗi file không tồn tại (.exe hoặc template image)
        if isinstance(e, FileNotFoundError):
            return "APP_NOT_FOUND"

        # Lỗi quyền thực thi OS
        if isinstance(e, PermissionError):
            return "APP_LAUNCH_FAILED"

        # Lỗi Timeout chung (Python built-in)
        if isinstance(e, TimeoutError):
            return "TIMEOUT"

        # Lỗi Timeout của Playwright (phải check trước PlaywrightError vì nó kế thừa)
        if isinstance(e, PlaywrightTimeoutError):
            return "PW_TIMEOUT"

        # Lỗi chung của Playwright (Cần bóc tách message)
        if isinstance(e, PlaywrightError):
            msg = str(e).lower()
            if "target closed" in msg or "browser has been closed" in msg:
                return "PW_CRASH"
            if "net::err" in msg or "dns" in msg or "name_not_resolved" in msg:
                return "PW_NETWORK_ERROR"

        # Lỗi Desktop UIA / pywinauto / Windows OS (Pattern matching trên tên class và message)
        e_type = type(e).__name__
        msg = str(e).lower()
        if "elementnotfound" in e_type.lower() or "elementnotfound" in msg:
            return "ELEMENT_NOT_FOUND"
        if "windownotfound" in e_type.lower() or "nosuchwindow" in msg:
            return "WINDOW_NOT_FOUND"
        if "elementnotvisible" in e_type.lower() or "disabled" in msg or "not writable" in msg:
            return "ELEMENT_NOT_INTERACTABLE"

        # Fallback cho mọi lỗi Python khác (KeyError, ValueError...)
        return "UNKNOWN_ERROR"
