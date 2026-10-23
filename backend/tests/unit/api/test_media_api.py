from __future__ import annotations

from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.v1.api_router import api_v1_router
from backend.app.core import config


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    # Trỏ AUDIT_MEDIAS_DIR về thư mục tạm
    monkeypatch.setattr(config, "AUDIT_MEDIAS_DIR", tmp_path)

    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    with TestClient(test_app) as test_client:
        yield test_client


def test_get_screenshot(client, tmp_path: Path):
    screenshot_file = tmp_path / "audit_artifacts" / "wf_123" / "action_login.png"
    screenshot_file.parent.mkdir(parents=True, exist_ok=True)
    screenshot_file.write_bytes(b"\x89PNG\r\n\x1a\nFake PNG bytes")

    response = client.get("/api/v1/media/screenshots/wf_123/action_login.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == b"\x89PNG\r\n\x1a\nFake PNG bytes"


def test_get_trace_file(client, tmp_path: Path):
    trace_file = tmp_path / "audit_artifacts" / "wf_123" / "trace_login.zip"
    trace_file.parent.mkdir(parents=True, exist_ok=True)
    trace_file.write_bytes(b"PK\x03\x04Fake Zip bytes")

    response = client.get("/api/v1/media/traces/wf_123/trace_login.zip")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.content == b"PK\x03\x04Fake Zip bytes"


def test_get_video_file(client, tmp_path: Path):
    video_file = tmp_path / "audit_artifacts" / "wf_123" / "video_record.webm"
    video_file.parent.mkdir(parents=True, exist_ok=True)
    video_file.write_bytes(b"\x1a\x45\xdf\xa3Fake WebM bytes")

    response = client.get("/api/v1/media/videos/wf_123/video_record.webm")
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/webm"
    assert response.content == b"\x1a\x45\xdf\xa3Fake WebM bytes"


def test_get_artifact_not_found(client):
    response = client.get("/api/v1/media/screenshots/non_existent.png")
    assert response.status_code == 404


def test_get_artifact_path_traversal_blocked(client):
    response = client.get("/api/v1/media/screenshots/../../passwords.txt")
    assert response.status_code in (403, 404)
