from backend.app.domains.execution.domain.exceptions import (
    ErrorMapper,
    ExecutorLogicError,
)
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class TestExecutionExceptions:
    # ========================================
    # ExecutorLogicError
    # ========================================

    def test_executor_logic_error_properties(self):
        err = ExecutorLogicError(
            message="Dialog content mismatched expected string",
            error_code="DIALOG_MISMATCH",
        )
        assert str(err) == "Dialog content mismatched expected string"
        assert err.error_code == "DIALOG_MISMATCH"

    def test_error_mapper_custom_logic_errors(self):
        codes = [
            "DIALOG_MISMATCH",
            "EXTRACT_FAILED",
            "CLIPBOARD_ERROR",
            "NO_EXECUTOR_FOUND",
            "UNKNOWN_ERROR",
        ]
        for code in codes:
            err = ExecutorLogicError("Sample error message", error_code=code)
            assert ErrorMapper.get_error_code(err) == code

    # ========================================
    # Playwright Web Errors
    # ========================================

    def test_error_mapper_playwright_timeout(self):
        err = PlaywrightTimeoutError("Timeout 5000ms exceeded waiting for locator")
        assert ErrorMapper.get_error_code(err) == "PW_TIMEOUT"

    def test_error_mapper_playwright_crash(self):
        err1 = PlaywrightError("Target page, context or browser has been closed")
        assert ErrorMapper.get_error_code(err1) == "PW_CRASH"

        err2 = PlaywrightError("Error: Target closed.")
        assert ErrorMapper.get_error_code(err2) == "PW_CRASH"

    def test_error_mapper_playwright_network_error(self):
        err1 = PlaywrightError(
            "net::ERR_NAME_NOT_RESOLVED at https://invalid-url.local"
        )
        assert ErrorMapper.get_error_code(err1) == "PW_NETWORK_ERROR"

        err2 = PlaywrightError("DNS probe finished with error")
        assert ErrorMapper.get_error_code(err2) == "PW_NETWORK_ERROR"

        err3 = PlaywrightError("name_not_resolved for some url")
        assert ErrorMapper.get_error_code(err3) == "PW_NETWORK_ERROR"

    # ========================================
    # Desktop / OS Errors
    # ========================================

    def test_error_mapper_file_not_found(self):
        err = FileNotFoundError("Could not find 'C:\\Program Files\\app.exe'")
        assert ErrorMapper.get_error_code(err) == "APP_NOT_FOUND"

    def test_error_mapper_permission_error(self):
        err = PermissionError("Access denied: cannot launch application")
        assert ErrorMapper.get_error_code(err) == "APP_LAUNCH_FAILED"

    def test_error_mapper_timeout_error(self):
        err = TimeoutError("Operation timed out after 30 seconds")
        assert ErrorMapper.get_error_code(err) == "TIMEOUT"

    def test_error_mapper_uia_element_not_found(self):
        """Mô phỏng lỗi từ pywinauto/UIA khi không tìm thấy element."""

        class ElementNotFoundError(Exception):
            pass

        err = ElementNotFoundError("Could not find element with automation_id='btnOK'")
        assert ErrorMapper.get_error_code(err) == "ELEMENT_NOT_FOUND"

    def test_error_mapper_uia_window_not_found(self):
        """Mô phỏng lỗi từ pywinauto khi không tìm thấy cửa sổ."""

        class WindowNotFoundError(Exception):
            pass

        err = WindowNotFoundError("Window 'Untitled - Notepad' not found")
        assert ErrorMapper.get_error_code(err) == "WINDOW_NOT_FOUND"

    def test_error_mapper_uia_element_not_interactable(self):
        """Mô phỏng lỗi khi element bị disabled hoặc không tương tác được."""

        class ElementNotVisibleError(Exception):
            pass

        err = ElementNotVisibleError("Button is disabled")
        assert ErrorMapper.get_error_code(err) == "ELEMENT_NOT_INTERACTABLE"

    # ========================================
    # Fallback
    # ========================================

    def test_error_mapper_fallback_unknown_error(self):
        err_val = ValueError("Invalid parameter supplied")
        assert ErrorMapper.get_error_code(err_val) == "UNKNOWN_ERROR"

        err_key = KeyError("missing_key")
        assert ErrorMapper.get_error_code(err_key) == "UNKNOWN_ERROR"

        err_gen = RuntimeError("Generic runtime issue")
        assert ErrorMapper.get_error_code(err_gen) == "UNKNOWN_ERROR"
