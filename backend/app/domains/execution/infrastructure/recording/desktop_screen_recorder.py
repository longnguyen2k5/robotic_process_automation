# backend/app/domains/execution/infrastructure/recording/desktop_screen_recorder.py
from __future__ import annotations

import logging
import os
from pathlib import Path
import shutil
import tempfile
import threading
import time
from typing import Callable

from PIL import Image, ImageGrab

logger = logging.getLogger(__name__)


class DesktopScreenRecorder:
    """Module quay màn hình desktop độc lập cho RPA.

    Chạy background worker thread để chụp màn hình định kỳ (FPS cấu hình được)
    và lưu trữ các frame trong thư mục tạm, sau đó xuất ra file video/animation (.mp4, .webm, .webp).
    """

    def __init__(
        self,
        frame_grabber: Callable[[], Image.Image | None] | None = None,
    ) -> None:
        """Khởi tạo recorder.

        Args:
            frame_grabber: Hàm tùy biến để chụp frame (tiện lợi cho unit test hoặc custom capture engine).
                           Nếu None, mặc định sử dụng PIL.ImageGrab.grab().
        """
        self._custom_frame_grabber = frame_grabber
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._is_recording = False
        self._output_path: Path | None = None
        self._fps: int = 10
        self._bbox: tuple[int, int, int, int] | None = None
        self._temp_dir: Path | None = None
        self._frame_count: int = 0
        self._frame_paths: list[Path] = []
        self._lock = threading.Lock()

    @property
    def is_recording(self) -> bool:
        """Kiểm tra trạng thái đang quay màn hình."""
        return self._is_recording

    def start(
        self,
        output_path: str | Path,
        fps: int = 10,
        bbox: tuple[int, int, int, int] | None = None,
    ) -> None:
        """Bắt đầu quay màn hình desktop.

        Args:
            output_path: Đường dẫn file kết quả (.webp, .webm, .mp4).
            fps: Số khung hình trên giây (khuyến nghị 5-15 fps cho desktop audit).
            bbox: Vùng chụp (left, top, right, bottom). Nếu None, chụp toàn bộ màn hình.
        """
        if self._is_recording:
            raise RuntimeError("⚠️ DesktopScreenRecorder đã đang hoạt động.")

        self._output_path = Path(output_path).resolve()
        self._output_path.parent.mkdir(parents=True, exist_ok=True)
        self._fps = max(1, fps)
        self._bbox = bbox
        self._frame_count = 0
        self._frame_paths = []
        self._stop_event.clear()

        # Tạo thư mục tạm lưu trữ frame
        self._temp_dir = Path(tempfile.mkdtemp(prefix="rpa_recording_"))

        self._is_recording = True
        self._thread = threading.Thread(
            target=self._record_loop,
            name="DesktopScreenRecorderThread",
            daemon=True,
        )
        self._thread.start()
        logger.info(
            f"🎥 Bắt đầu quay màn hình desktop -> '{self._output_path}' ({self._fps} FPS)"
        )

    def _grab_single_frame(self) -> Image.Image | None:
        """Chụp một frame duy nhất từ màn hình."""
        if self._custom_frame_grabber:
            return self._custom_frame_grabber()

        try:
            # Thử grab qua PIL ImageGrab
            return ImageGrab.grab(bbox=self._bbox, all_screens=True)
        except Exception as e:
            try:
                # Fallback nếu all_screens không được hỗ trợ
                return ImageGrab.grab(bbox=self._bbox)
            except Exception as ex:
                logger.debug(f"Không thể chụp frame màn hình: {ex!s}")
                return None

    def _record_loop(self) -> None:
        """Vòng lặp background thread ghi frame."""
        frame_interval = 1.0 / self._fps

        while not self._stop_event.is_set():
            loop_start = time.perf_counter()

            frame = self._grab_single_frame()
            if frame is not None and self._temp_dir and self._temp_dir.exists():
                try:
                    frame_path = (
                        self._temp_dir / f"frame_{self._frame_count:06d}.png"
                    )
                    # Giảm kích thước frame nếu cần hoặc lưu trực tiếp
                    frame.save(frame_path, format="PNG")
                    with self._lock:
                        self._frame_paths.append(frame_path)
                        self._frame_count += 1
                except Exception as e:
                    logger.debug(f"Lỗi khi lưu frame tạm: {e!s}")

            # Tính toán sleep để giữ đúng FPS
            elapsed = time.perf_counter() - loop_start
            sleep_time = frame_interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def stop_and_save(self) -> Path:
        """Dừng quay màn hình và kết xuất file video/animation hoàn chỉnh.

        Returns:
            Path: Đường dẫn file kết quả đã lưu.
        """
        if not self._is_recording:
            raise RuntimeError("⚠️ DesktopScreenRecorder chưa được khởi động.")

        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10.0)

        self._is_recording = False
        logger.info(
            f"⏹️ Dừng quay màn hình. Đã thu thập {self._frame_count} frames. Đang kết xuất video..."
        )

        try:
            assert self._output_path is not None
            self._compile_video(self._output_path)
            return self._output_path
        finally:
            self._cleanup_temp()

    def stop_and_discard(self) -> None:
        """Dừng quay màn hình và hủy bỏ video (dọn dẹp toàn bộ tài nguyên tạm)."""
        if not self._is_recording:
            return

        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)

        self._is_recording = False
        logger.info("🗑️ Đã hủy bỏ phiên quay màn hình và dọn dẹp file tạm.")
        self._cleanup_temp()

        # Xóa file output nếu đã tạo dở dang
        if self._output_path and self._output_path.exists():
            try:
                self._output_path.unlink()
            except Exception:
                pass

    def _compile_video(self, dest_path: Path) -> None:
        """Biên dịch danh sách frame thành file video hoặc animation."""
        with self._lock:
            paths = list(self._frame_paths)

        # Trường hợp không bắt được frame nào (ví dụ desktop session bị khóa hoàn toàn hoặc dừng tức thì)
        # Sinh 1 frame trống để đảm bảo file video/animation hợp lệ
        if not paths:
            logger.warning("⚠️ Không có frame nào được ghi. Tạo 1 frame tĩnh mặc định.")
            fallback_img = Image.new("RGB", (1280, 720), color=(30, 30, 30))
            if dest_path.suffix.lower() == ".webp":
                fallback_img.save(dest_path, format="WEBP")
            elif dest_path.suffix.lower() == ".mp4":
                # Thử opencv nếu có
                self._save_mp4_with_cv2([fallback_img], dest_path) or fallback_img.save(
                    dest_path.with_suffix(".webp"), format="WEBP"
                )
            else:
                fallback_img.save(dest_path, format="WEBP")
            return

        frame_duration_ms = max(20, int(1000 / self._fps))
        ext = dest_path.suffix.lower()

        # Kiểm tra nếu định dạng là .mp4 và có OpenCV
        if ext == ".mp4":
            images = [Image.open(p) for p in paths]
            saved = self._save_mp4_with_cv2(images, dest_path)
            for im in images:
                im.close()
            if saved:
                return
            # Nếu không có cv2/ffmpeg để render MP4, fallback lưu dạng animated WebP
            logger.warning(
                f"⚠️ OpenCV (cv2) không sẵn sàng để encode .mp4. Lưu dưới định dạng animated WebP tại '{dest_path}'."
            )

        # Mặc định biên dịch Animated WebP (Hỗ trợ native bởi mọi trình duyệt hiện đại, nén cao, không cần ffmpeg)
        first_img = Image.open(paths[0])
        remaining_imgs = [Image.open(p) for p in paths[1:]]

        try:
            first_img.save(
                dest_path,
                format="WEBP",
                save_all=True,
                append_images=remaining_imgs,
                duration=frame_duration_ms,
                loop=0,
                quality=80,
            )
            logger.info(f"✅ Đã kết xuất video audit thành công tại: {dest_path}")
        finally:
            first_img.close()
            for img in remaining_imgs:
                img.close()

    def _save_mp4_with_cv2(self, images: list[Image.Image], dest_path: Path) -> bool:
        """Thử encode MP4 qua OpenCV nếu thư viện cv2 có mặt."""
        try:
            import cv2
            import numpy as np

            first = images[0]
            w, h = first.size
            # Ưu tiên H.264 (avc1) để mọi trình duyệt (Chrome/Edge/Safari) phát được qua thẻ <video>
            fourcc = cv2.VideoWriter_fourcc(*"avc1")
            out = cv2.VideoWriter(str(dest_path), fourcc, float(self._fps), (w, h))
            if not out.isOpened():
                # Fallback sang mp4v nếu avc1 không mở được
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                out = cv2.VideoWriter(str(dest_path), fourcc, float(self._fps), (w, h))

            for img in images:
                frame_np = np.array(img.convert("RGB"))
                frame_bgr = cv2.cvtColor(frame_np, cv2.COLOR_RGB2BGR)
                out.write(frame_bgr)

            out.release()
            return True
        except ImportError:
            return False
        except Exception as e:
            logger.warning(f"Lỗi khi encode MP4 bằng cv2: {e!s}")
            return False

    def _cleanup_temp(self) -> None:
        """Xóa thư mục tạm thời chứa các frame đã chụp."""
        if self._temp_dir and self._temp_dir.exists():
            try:
                shutil.rmtree(self._temp_dir, ignore_errors=True)
            except Exception as e:
                logger.debug(f"Không thể xóa thư mục tạm: {e!s}")
        self._temp_dir = None
        self._frame_paths = []
