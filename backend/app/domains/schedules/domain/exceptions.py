class ScheduleError(Exception):
    """Lỗi cơ bản trong domain Schedules."""
    pass


class ScheduleNotFoundError(ScheduleError):
    """Không tìm thấy lịch trình theo định danh yêu cầu."""
    pass


class InvalidScheduleError(ScheduleError):
    """Dữ liệu cấu hình lịch trình không hợp lệ."""
    pass
