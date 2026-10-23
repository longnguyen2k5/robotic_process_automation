from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from backend.app.infrastructure.database.models import ChangeModel


class IChangeRepository(ABC):
    """
    Interface định nghĩa các thao tác lưu trữ và truy vấn đối với Change (kịch bản cấu hình).
    """

    @abstractmethod
    def create(
        self,
        name: str,
        blueprint_id: str,
        inputs: dict[str, Any],
        description: str | None = None,
        options_override: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> ChangeModel:
        """Tạo mới một Change."""
        ...

    @abstractmethod
    def get_by_id(self, change_id: str) -> ChangeModel | None:
        """Tìm Change theo ID."""
        ...

    @abstractmethod
    def get_by_ids(self, change_ids: list[str]) -> list[ChangeModel]:
        """Lấy danh sách các Change theo danh sách ID (phục vụ batch processing)."""
        ...

    @abstractmethod
    def list_changes(
        self,
        blueprint_id: str | None = None,
        search: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ChangeModel], int]:
        """Truy vấn danh sách Changes với tìm kiếm, lọc và phân trang. Trả về (items, total)."""
        ...

    @abstractmethod
    def update(
        self,
        change_id: str,
        name: str | None = None,
        description: str | None = None,
        inputs: dict[str, Any] | None = None,
        options_override: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> ChangeModel | None:
        """Cập nhật thông tin và tham số của một Change."""
        ...

    @abstractmethod
    def delete(self, change_id: str) -> bool:
        """Xóa một Change theo ID."""
        ...
