import datetime
import uuid
from typing import Any

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def generate_uuid() -> str:
    """Tạo chuỗi UUID v4 chuẩn làm khóa chính"""
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Lớp Base Declarative chuẩn SQLAlchemy 2.0+"""

    def to_dict(self) -> dict[str, Any]:
        """Convert model instance sang dictionary cơ bản"""
        result = {}
        for col in self.__table__.columns:
            val = getattr(self, col.name)
            if isinstance(val, (datetime.datetime, datetime.date)):
                val = val.isoformat()
            result[col.name] = val
        return result


class TimestampMixin:
    """Mixin tự động quản lý created_at và updated_at"""

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
