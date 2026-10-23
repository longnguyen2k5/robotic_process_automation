from __future__ import annotations


class DispatcherError(Exception):
    """Base exception cho toàn bộ domain dispatcher."""

    pass


class WorkflowDispatchError(DispatcherError):
    """Ngoại lệ khi không thể kích hoạt workflow trên Temporal."""

    pass


class InvalidPlanInputError(DispatcherError):
    """Ngoại lệ khi dữ liệu đầu vào của plan không hợp lệ."""

    pass
