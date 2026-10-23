from __future__ import annotations


class ChangeDomainError(Exception):
    """Lỗi cơ sở thuộc domain Changes."""
    pass


class ChangeNotFoundError(ChangeDomainError):
    """Ném ra khi không tìm thấy Change theo ID."""
    pass


class InvalidChangeDataError(ChangeDomainError):
    """Ném ra khi dữ liệu Change không hợp lệ."""
    pass
