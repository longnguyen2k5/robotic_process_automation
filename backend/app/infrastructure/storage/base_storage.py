# app/infrastructure/storage/base_storage.py
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Literal

StorageCategory = Literal["audit", "assets"]


class BaseStorageService(ABC):
    @abstractmethod
    async def upload_file(
        self,
        category: StorageCategory,
        relative_path: str,
        content_or_file: bytes | Path,
    ) -> str:
        """
        Lưu trữ file theo category (audit hoặc assets).
        - category="audit": Lưu screenshots, trace zip, logs của từng run execution.
        - category="assets": Lưu ảnh mẫu template matching (OpenCV), font OCR, v.v.
        Trả về đường dẫn tương đối chuẩn POSIX (dùng để lưu vào DTO / DB).
        """
        pass

    @abstractmethod
    def get_file_path(self, category: StorageCategory, relative_path: str) -> Path:
        """
        Kiểm tra an toàn path traversal và trả về đường dẫn file vật lý an toàn.
        Ném PermissionError nếu vi phạm phạm vi lưu trữ, FileNotFoundError nếu file không tồn tại.
        """
        pass

    @abstractmethod
    def file_exists(self, category: StorageCategory, relative_path: str) -> bool:
        """Kiểm tra file có tồn tại trên storage không (phục vụ pre-flight check)."""
        pass
