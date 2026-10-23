import logging
from typing import Any, Generic, TypeVar

from backend.app.domains.execution.domain.exceptions import ExecutorLogicError

logger = logging.getLogger("BijectiveRegistry")

T = TypeVar("T")


class BijectiveRegistry(Generic[T]):
    """
    Sổ đăng ký song ánh (1-to-1 Bijective Mapping) giữa Scope Alias và Thực thể Vật lý (Desktop/Web).

    Nguyên tắc cốt lõi:
    1. Mỗi Scope Alias (chuỗi định danh người dùng đặt) chỉ đại diện duy nhất cho 1 Thực thể Vật lý.
    2. Mỗi Thực thể Vật lý (HWND của Desktop, Page instance của Playwright) chỉ được gán duy nhất cho 1 Scope.
    3. Hỗ trợ Unbound Entity Filter: cung cấp danh sách tất cả entity_id đã bind để khi quét cửa sổ/tab mới,
       hoàn toàn loại trừ các thực thể cũ, tránh nhầm lẫn giữa các ứng dụng/tab có cùng tiêu đề hoặc URL.
    """

    def __init__(self, name: str = "Registry"):
        self.name = name
        self._scope_to_entity: dict[str, T] = {}
        self._scope_to_entity_id: dict[str, Any] = {}
        self._entity_id_to_scope: dict[Any, str] = {}

    def register(self, scope: str, entity: T, entity_id: Any) -> None:
        """
        Đăng ký một thực thể mới với Scope Alias.
        Bảo đảm không ghi đè âm thầm (Fail-fast).
        """
        if not scope or not isinstance(scope, str) or not scope.strip():
            raise ExecutorLogicError(
                message=f"[{self.name}] Scope alias không được để trống.",
                error_code="SCOPE_NOT_FOUND",
            )

        scope = scope.strip()

        if scope in self._scope_to_entity:
            raise ExecutorLogicError(
                message=f"[{self.name}] Scope alias '{scope}' đã tồn tại và đang trỏ tới thực thể khác.",
                error_code="SCOPE_ALREADY_EXISTS",
            )

        if entity_id in self._entity_id_to_scope:
            existing_scope = self._entity_id_to_scope[entity_id]
            raise ExecutorLogicError(
                message=(
                    f"[{self.name}] Thực thể ID '{entity_id}' đã được gán cho scope '{existing_scope}', "
                    f"không thể gán thêm cho scope '{scope}'."
                ),
                error_code="SCOPE_ALREADY_EXISTS",
            )

        self._scope_to_entity[scope] = entity
        self._scope_to_entity_id[scope] = entity_id
        self._entity_id_to_scope[entity_id] = scope
        logger.info(f"[{self.name}] ✅ Đã gán thành công Scope '{scope}' ↔ Thực thể ID: {entity_id}")

    def get(self, scope: str) -> T:
        """
        Lấy thực thể theo Scope Alias.
        Báo lỗi chuẩn hóa SCOPE_NOT_FOUND nếu không tìm thấy.
        """
        if not scope or not isinstance(scope, str):
            raise ExecutorLogicError(
                message=f"[{self.name}] Scope alias không hợp lệ.",
                error_code="SCOPE_NOT_FOUND",
            )

        scope = scope.strip()
        if scope not in self._scope_to_entity:
            raise ExecutorLogicError(
                message=f"[{self.name}] Không tìm thấy thực thể cho scope '{scope}'. Scope chưa được khởi tạo hoặc đã bị đóng.",
                error_code="SCOPE_NOT_FOUND",
            )

        return self._scope_to_entity[scope]

    def get_or_none(self, scope: str) -> T | None:
        """Lấy thực thể theo Scope Alias hoặc None nếu không tồn tại."""
        if not scope or not isinstance(scope, str):
            return None
        return self._scope_to_entity.get(scope.strip())

    def has(self, scope: str) -> bool:
        """Kiểm tra xem scope alias đã tồn tại chưa."""
        if not scope or not isinstance(scope, str):
            return False
        return scope.strip() in self._scope_to_entity

    def has_entity_id(self, entity_id: Any) -> bool:
        """Kiểm tra xem entity_id đã được gán vào scope nào chưa."""
        return entity_id in self._entity_id_to_scope

    def unregister(self, scope: str) -> T | None:
        """Hủy đăng ký scope (khi app hoặc tab bị đóng)."""
        if not scope or not isinstance(scope, str):
            return None

        scope = scope.strip()
        entity = self._scope_to_entity.pop(scope, None)
        entity_id = self._scope_to_entity_id.pop(scope, None)
        if entity_id is not None:
            self._entity_id_to_scope.pop(entity_id, None)

        if entity is not None:
            logger.info(f"[{self.name}] 🗑️ Đã giải phóng Scope '{scope}' (Thực thể ID: {entity_id})")
        return entity

    def all_assigned_entity_ids(self) -> set[Any]:
        """
        Trả về tập hợp toàn bộ ID của các thực thể đã được gán.
        Dùng cho Unbound Entity Filter để loại trừ khỏi quá trình tìm kiếm cửa sổ/tab mới.
        """
        return set(self._entity_id_to_scope.keys())

    def all_assigned_scopes(self) -> list[str]:
        """Danh sách tất cả các scope alias đang hoạt động."""
        return list(self._scope_to_entity.keys())

    def clear(self) -> None:
        """Xóa toàn bộ registry."""
        self._scope_to_entity.clear()
        self._scope_to_entity_id.clear()
        self._entity_id_to_scope.clear()
        logger.info(f"[{self.name}] Đã xóa toàn bộ sổ đăng ký.")
