from __future__ import annotations

from pathlib import Path
import pytest

from backend.app.infrastructure.storage.local_storage import LocalStorageService


@pytest.mark.asyncio
async def test_local_storage_upload_and_get(tmp_path: Path):
    storage = LocalStorageService(root_dir=tmp_path)

    # 1. Test category 'audit' (file Path)
    src_file = tmp_path / "temp" / "trace.zip"
    src_file.parent.mkdir(parents=True, exist_ok=True)
    src_file.write_bytes(b"PK0304trace")

    rel_url = await storage.upload_file(
        category="audit",
        relative_path="wf_001/run_001/actions/step1.yaml/trace.zip",
        content_or_file=src_file,
    )
    assert rel_url == "wf_001/run_001/actions/step1.yaml/trace.zip"

    # Lấy đường dẫn an toàn
    resolved = storage.get_file_path(category="audit", relative_path=rel_url)
    assert resolved.exists()
    assert resolved.read_bytes() == b"PK0304trace"
    assert storage.file_exists(category="audit", relative_path=rel_url) is True

    # 2. Test category 'assets' (bytes content)
    asset_rel = "sap/images/btn_login.png"
    asset_url = await storage.upload_file(
        category="assets",
        relative_path=asset_rel,
        content_or_file=b"fake_image_bytes",
    )
    assert asset_url == "sap/images/btn_login.png"
    asset_path = storage.get_file_path(category="assets", relative_path=asset_url)
    assert asset_path.exists()
    assert asset_path.read_bytes() == b"fake_image_bytes"
    assert storage.file_exists(category="assets", relative_path=asset_url) is True


def test_local_storage_path_traversal(tmp_path: Path):
    storage = LocalStorageService(root_dir=tmp_path)

    with pytest.raises(PermissionError):
        storage.get_file_path(category="audit", relative_path="../../etc/passwd")

    with pytest.raises(FileNotFoundError):
        storage.get_file_path(category="audit", relative_path="non_existent_file.zip")

    assert storage.file_exists(category="audit", relative_path="non_existent.zip") is False
