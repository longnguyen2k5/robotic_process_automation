from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from backend.app.core import config
from backend.app.infrastructure.storage.base_storage import BaseStorageService
from backend.app.infrastructure.storage.local_storage import LocalStorageService


def get_storage_service() -> BaseStorageService:
    """Dependency cung cấp StorageService để lưu trữ và truy xuất file audit artifacts / traces."""
    base_dir: Path = config.AUDIT_MEDIAS_DIR.resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    return LocalStorageService(base_dir=base_dir)


__all__ = ["get_storage_service"]
