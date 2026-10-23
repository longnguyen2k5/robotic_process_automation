import ctypes
import logging
import re
from typing import Any

import psutil

try:
    import win32con
    import win32event
    import win32gui
    import win32process
    import win32api
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

logger = logging.getLogger("OSProbes")


class OSProbes:
    """
    Tập hợp các tiện ích tương tác cấp hệ điều hành Windows (Win32 API)
    phục vụ kiểm tra trạng thái tiến trình, cửa sổ và độ phản hồi của ứng dụng.
    """

    @staticmethod
    def is_hung_app_window(hwnd: int) -> bool:
        """
        Kiểm tra xem cửa sổ có đang bị đơ/treo không (IsHungAppWindow Win32 API).
        Trả về True nếu thread sở hữu cửa sổ không phản hồi thông điệp (hung/frozen).
        """
        if not hwnd or hwnd <= 0:
            return False
        try:
            user32 = ctypes.windll.user32
            return bool(user32.IsHungAppWindow(hwnd))
        except Exception as e:
            logger.debug(f"Không thể kiểm tra IsHungAppWindow cho hwnd {hwnd}: {e}")
            return False

    @staticmethod
    def wait_for_input_idle(pid: int, timeout_ms: int = 5000) -> bool:
        """
        Chờ tiến trình hoàn tất khởi tạo và rơi vào trạng thái chờ nhập liệu (WaitForInputIdle).
        Trả về True nếu ứng dụng đã sẵn sàng, False nếu quá thời gian timeout.
        """
        if not HAS_WIN32 or pid <= 0:
            return True

        PROCESS_QUERY_INFORMATION = 0x0400
        SYNCHRONIZE = 0x00100000

        try:
            h_proc = win32api.OpenProcess(
                PROCESS_QUERY_INFORMATION | SYNCHRONIZE, False, pid
            )
            if not h_proc:
                return True
            try:
                # 0 = WAIT_OBJECT_0 (thành công), 0x0102 = WAIT_TIMEOUT
                ret = win32event.WaitForInputIdle(h_proc, timeout_ms)
                return ret == 0
            finally:
                win32api.CloseHandle(h_proc)
        except Exception as e:
            logger.debug(f"WaitForInputIdle cho pid {pid} trả về lỗi: {e}")
            return True

    @staticmethod
    def find_window_by_criteria(
        title_pattern: str | None = None,
        pid: int | None = None,
        class_name: str | None = None,
        process_name: str | None = None,
        visible_only: bool = True,
        excluded_hwnds: set[int] | None = None,
        min_width: int = 0,
        min_height: int = 0,
        require_title: bool = False,
    ) -> int | None:
        """
        Tìm kiếm HWND của cửa sổ thỏa mãn các tiêu chí: tiêu đề (regex), class name, PID, hoặc process name.
        Hỗ trợ excluded_hwnds để loại bỏ các cửa sổ đã được bind vào scope khác (Unbound Entity Filter).
        Hỗ trợ min_width, min_height, require_title để loại bỏ Splash Screen và các helper window phụ trợ.
        Trả về HWND đầu tiên tìm thấy hoặc None.
        """
        if not HAS_WIN32:
            return None

        # Nếu có pid hoặc process_name, xác định tập hợp PIDs hợp lệ (bao gồm cả cây tiến trình con)
        allowed_pids: set[int] | None = None
        if pid is not None:
            try:
                parent_proc = psutil.Process(pid)
                allowed_pids = {pid} | {c.pid for c in parent_proc.children(recursive=True)}
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                allowed_pids = {pid}

        if process_name:
            pname_pids = set()
            clean_pname = process_name.lower().removesuffix(".exe")
            for proc in psutil.process_iter(["pid", "name"]):
                try:
                    name = (proc.info["name"] or "").lower().removesuffix(".exe")
                    if name == clean_pname:
                        pname_pids.add(proc.info["pid"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            if allowed_pids is not None:
                allowed_pids &= pname_pids
            else:
                allowed_pids = pname_pids

        title_regex = re.compile(title_pattern, re.IGNORECASE) if title_pattern else None
        found_hwnd: int | None = None

        def enum_window_callback(hwnd: int, extra: Any) -> bool:
            nonlocal found_hwnd
            if visible_only and not win32gui.IsWindowVisible(hwnd):
                return True

            # Bỏ qua các HWND đã được gắn vào Scope khác (Unbound Filter)
            if excluded_hwnds and hwnd in excluded_hwnds:
                if win32gui.IsWindow(hwnd):
                    return True

            # Kiểm tra kích thước cửa sổ (Window Size Filter)
            if min_width > 0 or min_height > 0:
                try:
                    rect = win32gui.GetWindowRect(hwnd)
                    w = rect[2] - rect[0]
                    h = rect[3] - rect[1]
                    if w < min_width or h < min_height:
                        return True
                except Exception:
                    return True

            # Kiểm tra PID (hỗ trợ cả PID mẹ và cây tiến trình con)
            if allowed_pids is not None:
                _, w_pid = win32process.GetWindowThreadProcessId(hwnd)
                if w_pid not in allowed_pids:
                    return True
            elif pid is not None:
                _, w_pid = win32process.GetWindowThreadProcessId(hwnd)
                if w_pid != pid:
                    return True

            # Kiểm tra Class Name
            if class_name:
                w_class = win32gui.GetClassName(hwnd)
                if class_name.lower() != w_class.lower():
                    return True

            # Kiểm tra Title không rỗng nếu require_title=True
            w_title = win32gui.GetWindowText(hwnd) or ""
            if require_title and not w_title.strip():
                return True

            # Kiểm tra Title Pattern
            if title_regex:
                if not title_regex.search(w_title):
                    return True

            found_hwnd = hwnd
            return False  # Dừng tìm kiếm

        try:
            win32gui.EnumWindows(enum_window_callback, None)
        except Exception:
            pass

        return found_hwnd

    @staticmethod
    def get_window_info(hwnd: int) -> dict[str, Any]:
        """Lấy thông tin tiêu đề, PID, class_name của một HWND."""
        if not HAS_WIN32 or not hwnd or hwnd <= 0:
            return {}
        try:
            title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            class_name = win32gui.GetClassName(hwnd) or ""
            return {"hwnd": hwnd, "title": title, "pid": pid, "class_name": class_name}
        except Exception as e:
            logger.debug(f"Không thể đọc thông tin window HWND {hwnd}: {e}")
            return {"hwnd": hwnd}

    @staticmethod
    def bring_window_to_front(hwnd: int) -> bool:
        """
        Đưa cửa sổ lên phía trước và kích hoạt focus.
        Sử dụng AttachThreadInput, Alt-key trigger và SwitchToThisWindow để vượt qua Foreground Lock.
        """
        if not HAS_WIN32 or not hwnd or hwnd <= 0:
            return False

        try:
            if not win32gui.IsWindow(hwnd):
                return False

            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32

            fg_hwnd = user32.GetForegroundWindow()
            cur_thread_id = kernel32.GetCurrentThreadId()
            fg_thread_id = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0

            attached = False
            if fg_thread_id and fg_thread_id != cur_thread_id:
                try:
                    attached = bool(user32.AttachThreadInput(cur_thread_id, fg_thread_id, True))
                except Exception:
                    attached = False

            try:
                if user32.IsIconic(hwnd):
                    # 9 = SW_RESTORE (khôi phục nếu đang bị thu nhỏ)
                    user32.ShowWindow(hwnd, 9)
                elif user32.IsZoomed(hwnd):
                    # 3 = SW_SHOWMAXIMIZED (giữ nguyên phóng to toàn màn hình nếu đang maximize)
                    user32.ShowWindow(hwnd, 3)
                else:
                    # 5 = SW_SHOW (kích hoạt theo kích thước hiện tại, không làm đổi size)
                    user32.ShowWindow(hwnd, 5)

                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)

                # Kiểm tra xác thực xem cửa sổ đã lên foreground chưa
                if user32.GetForegroundWindow() != hwnd:
                    # Alt-key trick giải phóng Foreground Lockout của Windows
                    # VK_MENU = 0x12
                    user32.keybd_event(0x12, 0, 0, 0)
                    user32.keybd_event(0x12, 0, 2, 0)  # KEYEVENTF_KEYUP = 2
                    user32.SetForegroundWindow(hwnd)

                    # Thử thêm SwitchToThisWindow nếu vẫn chưa active
                    if user32.GetForegroundWindow() != hwnd:
                        try:
                            user32.SwitchToThisWindow(hwnd, True)
                        except Exception:
                            pass
            finally:
                if attached:
                    try:
                        user32.AttachThreadInput(cur_thread_id, fg_thread_id, False)
                    except Exception:
                        pass

            import time
            time.sleep(0.05)

            return user32.GetForegroundWindow() == hwnd or bool(user32.IsWindowVisible(hwnd))
        except Exception as e:
            logger.debug(f"Lỗi đưa cửa sổ {hwnd} lên đầu: {e}")
            return False

    @staticmethod
    def close_window(hwnd: int) -> bool:
        """
        Gửi thông điệp WM_CLOSE để đóng cửa sổ lịch sự và an toàn.
        """
        if not HAS_WIN32 or not hwnd or hwnd <= 0:
            return False

        try:
            if win32gui.IsWindow(hwnd):
                # 0x0010 = WM_CLOSE
                win32gui.PostMessage(hwnd, 0x0010, 0, 0)
                return True
        except Exception as e:
            logger.debug(f"Không thể đóng cửa sổ HWND {hwnd}: {e}")
            return False
        return False

    @staticmethod
    def is_process_running(pid: int) -> bool:
        """Kiểm tra xem PID có đang hoạt động trong hệ thống hay không."""
        try:
            p = psutil.Process(pid)
            return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return False

    @staticmethod
    def kill_process_tree(pid: int, timeout_s: float = 3.0) -> None:
        """Dọn dẹp và buộc dừng toàn bộ cây tiến trình (process và các tiến trình con)."""
        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            for child in children:
                try:
                    child.terminate()
                except Exception:
                    pass
            parent.terminate()

            gone, alive = psutil.wait_procs(children + [parent], timeout=timeout_s)
            for p in alive:
                try:
                    p.kill()
                except Exception:
                    pass
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
