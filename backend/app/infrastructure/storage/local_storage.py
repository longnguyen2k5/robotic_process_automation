# app/infrastructure/storage/local_storage.py
import os
import shutil
from pathlib import Path

from backend.app.infrastructure.storage.base_storage import (
    BaseStorageService,
    StorageCategory,
)


def _to_fs_path(p: Path) -> Path:
    """Trên Windows, tự động chuyển đổi sang Extended-Length Path (\\\\?\\) để tránh giới hạn MAX_PATH (260 ký tự)."""
    if os.name == "nt":
        s = str(p.resolve())
        if not s.startswith("\\\\?\\") and not s.startswith("\\\\"):
            return Path("\\\\?\\" + s)
    return p


class LocalStorageService(BaseStorageService):
    def __init__(
        self,
        root_dir: str | Path | None = None,
        base_dir: str | Path | None = None,
    ):
        self.root_dir = Path(root_dir or base_dir or "./storage").resolve()
        self.category_dirs: dict[str, Path] = {
            "audit": self.root_dir / "audit_artifacts",
            "assets": self.root_dir / "assets",
        }
        for d in self.category_dirs.values():
            _to_fs_path(d).mkdir(parents=True, exist_ok=True)

    def _get_category_dir(self, category: StorageCategory) -> Path:
        if category not in self.category_dirs:
            d = self.root_dir / category
            _to_fs_path(d).mkdir(parents=True, exist_ok=True)
            self.category_dirs[category] = d
        return self.category_dirs[category]

    async def upload_file(
        self,
        category: StorageCategory,
        relative_path: str,
        content_or_file: bytes | Path,
    ) -> str:
        base_dir = self._get_category_dir(category)
        candidate = Path(relative_path)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (base_dir / candidate).resolve()

        if not str(resolved).startswith(str(base_dir)):
            raise PermissionError(
                f"Truy cập file ngoài phạm vi thư mục lưu trữ '{category}'."
            )

        fs_resolved = _to_fs_path(resolved)
        fs_resolved.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(content_or_file, Path):
            fs_src = _to_fs_path(Path(content_or_file))
            shutil.copy2(str(fs_src), str(fs_resolved))
        else:
            fs_resolved.write_bytes(content_or_file)

        return resolved.relative_to(base_dir).as_posix()

    def get_file_path(self, category: StorageCategory, relative_path: str) -> Path:
        base_dir = self._get_category_dir(category)
        candidate = Path(relative_path)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (base_dir / candidate).resolve()

        if not str(resolved).startswith(str(base_dir)):
            raise PermissionError(
                f"Truy cập file ngoài phạm vi thư mục lưu trữ '{category}'."
            )

        fs_resolved = _to_fs_path(resolved)
        if not fs_resolved.exists() or not fs_resolved.is_file():
            raise FileNotFoundError(
                f"Không tìm thấy file tại '{relative_path}' trong category '{category}'."
            )

        return fs_resolved

    def file_exists(self, category: StorageCategory, relative_path: str) -> bool:
        base_dir = self._get_category_dir(category)
        candidate = Path(relative_path)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (base_dir / candidate).resolve()

        fs_resolved = _to_fs_path(resolved)
        return (
            str(resolved).startswith(str(base_dir))
            and fs_resolved.exists()
            and fs_resolved.is_file()
        )
