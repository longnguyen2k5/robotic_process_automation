from __future__ import annotations

import threading
from typing import Literal

from backend.app.domains.compiler.application.dtos.symbol_dtos import (
    ActionSymbolDTO,
    StepSymbolDTO,
)
from backend.app.domains.compiler.infrastructure.symbol_reader import (
    GitOpsSymbolReader,
)


class SymbolRegistryService:
    """
    Application Service quản lý cache và truy xuất Step/Action symbols.
    Đóng vai trò là wrapper phân tầng DDD, hỗ trợ in-memory cache và sẵn sàng mở rộng sang Redis cache.
    """

    def __init__(self, symbol_reader: GitOpsSymbolReader):
        self.symbol_reader = symbol_reader
        self._lock = threading.Lock()
        self._step_symbols_cache: dict[str, StepSymbolDTO] | None = None
        self._action_symbols_cache: dict[str, ActionSymbolDTO] | None = None

    def get_step_symbols(self, force_refresh: bool = False) -> list[StepSymbolDTO]:
        """Lấy danh sách Step symbols từ cache hoặc load từ GitOps repo."""
        with self._lock:
            if self._step_symbols_cache is None or force_refresh:
                symbols_list = self.symbol_reader.read_step_symbols()
                self._step_symbols_cache = {s.step_id: s for s in symbols_list}
            return list(self._step_symbols_cache.values())

    def get_action_symbols(self, force_refresh: bool = False) -> list[ActionSymbolDTO]:
        """Lấy danh sách Action symbols từ cache hoặc load từ GitOps repo."""
        with self._lock:
            if self._action_symbols_cache is None or force_refresh:
                symbols_list = self.symbol_reader.read_action_symbols()
                self._action_symbols_cache = {a.action_id: a for a in symbols_list}
            return list(self._action_symbols_cache.values())

    def get_step_symbol(self, step_id: str) -> StepSymbolDTO | None:
        """Lấy thông tin của 1 Step Symbol cụ thể."""
        if self._step_symbols_cache is None:
            self.get_step_symbols()
        assert self._step_symbols_cache is not None
        return self._step_symbols_cache.get(step_id)

    def get_action_symbol(self, action_id: str) -> ActionSymbolDTO | None:
        """Lấy thông tin của 1 Action Symbol cụ thể."""
        if self._action_symbols_cache is None:
            self.get_action_symbols()
        assert self._action_symbols_cache is not None
        return self._action_symbols_cache.get(action_id)

    def invalidate_cache(self, symbol_type: Literal["steps", "actions", "all"] | None = "all") -> None:
        """Xóa cache để buộc tải lại dữ liệu mới nhất khi có thay đổi (Commit, PR Merge, Modify file)."""
        with self._lock:
            if symbol_type in ("steps", "all", None):
                self._step_symbols_cache = None
            if symbol_type in ("actions", "all", None):
                self._action_symbols_cache = None
