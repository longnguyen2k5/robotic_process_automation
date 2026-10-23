# backend/tests/unit/execution/test_desktop_screen_recorder.py
from pathlib import Path
import time
import pytest
from PIL import Image

from backend.app.domains.execution.infrastructure.recording.desktop_screen_recorder import (
    DesktopScreenRecorder,
)


def _mock_frame_generator():
    counter = 0

    def grabber():
        nonlocal counter
        counter += 1
        color = (counter * 30 % 255, 100, 150)
        return Image.new("RGB", (200, 150), color=color)

    return grabber


class TestDesktopScreenRecorder:
    def test_recorder_save_lifecycle(self, tmp_path: Path):
        output_file = tmp_path / "recordings" / "test_video.webp"
        grabber = _mock_frame_generator()
        recorder = DesktopScreenRecorder(frame_grabber=grabber)

        assert recorder.is_recording is False

        recorder.start(output_path=output_file, fps=10)
        assert recorder.is_recording is True

        # Đợi để capture vài frame
        time.sleep(0.35)

        saved_path = recorder.stop_and_save()
        assert recorder.is_recording is False
        assert saved_path == output_file
        assert output_file.exists()
        assert output_file.stat().st_size > 0

        # Kiểm tra file đã lưu là image/animation hợp lệ
        with Image.open(output_file) as img:
            assert img.size == (200, 150)

    def test_recorder_discard_lifecycle(self, tmp_path: Path):
        output_file = tmp_path / "test_discard.webp"
        grabber = _mock_frame_generator()
        recorder = DesktopScreenRecorder(frame_grabber=grabber)

        recorder.start(output_path=output_file, fps=10)
        assert recorder.is_recording is True
        time.sleep(0.2)

        recorder.stop_and_discard()
        assert recorder.is_recording is False
        assert not output_file.exists()

    def test_recorder_already_recording_raises(self, tmp_path: Path):
        output_file = tmp_path / "test.webp"
        recorder = DesktopScreenRecorder(frame_grabber=_mock_frame_generator())

        recorder.start(output_path=output_file, fps=10)
        try:
            with pytest.raises(RuntimeError, match="đã đang hoạt động"):
                recorder.start(output_path=output_file, fps=10)
        finally:
            recorder.stop_and_discard()

    def test_recorder_stop_without_start_raises(self):
        recorder = DesktopScreenRecorder()
        with pytest.raises(RuntimeError, match="chưa được khởi động"):
            recorder.stop_and_save()

    def test_recorder_handles_empty_frames_gracefully(self, tmp_path: Path):
        output_file = tmp_path / "test_empty.webp"
        # Grabber luôn trả về None (mô phỏng màn hình bị khóa không capture được)
        recorder = DesktopScreenRecorder(frame_grabber=lambda: None)

        recorder.start(output_path=output_file, fps=10)
        saved_path = recorder.stop_and_save()

        assert saved_path.exists()
        assert saved_path.stat().st_size > 0
