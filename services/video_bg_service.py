"""
Video Background Service for MeetTime V3.
Provides high-performance, hardware-efficient animated video background playback
for popup reminders and UI dialogs using PyAV (av) and Pillow (PIL).
"""
import os
import sys
import time
import queue
import logging
import threading
from typing import Optional, Tuple
from PIL import Image, ImageTk, ImageDraw

logger = logging.getLogger("MeetTime.VideoBG")


def get_popup_video_path(db=None) -> Optional[str]:
    """
    Resolve the path to the popup background video.
    Checks:
    1. Database custom setting 'popup_video_path' if set and valid.
    2. PyInstaller sys._MEIPASS assets directory.
    3. Executable assets / _internal assets directory.
    4. Project root assets directory.
    5. User uploaded asset fallback.
    """
    if db:
        try:
            custom_path = db.get_setting("popup_video_path", "")
            if custom_path and os.path.exists(custom_path) and os.path.getsize(custom_path) > 1000:
                return os.path.abspath(custom_path)
        except Exception:
            pass

    # Check packaged/project assets
    candidates = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(os.path.join(sys._MEIPASS, "assets", "popup_bg.mp4"))

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.append(os.path.join(exe_dir, "assets", "popup_bg.mp4"))
        candidates.append(os.path.join(exe_dir, "_internal", "assets", "popup_bg.mp4"))

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(project_root, "assets", "popup_bg.mp4"))
    candidates.append(os.path.abspath(os.path.join("assets", "popup_bg.mp4")))
    candidates.append(os.path.join(os.getcwd(), "assets", "popup_bg.mp4"))

    # Uploaded fallback location
    user_uploaded = r"C:\Users\user\.gemini\antigravity\brain\454746a5-6e6f-4e98-9779-2f5701397e5f\.user_uploaded\media_1795433448274_4baccb5d.mp4"
    candidates.append(user_uploaded)

    for p in candidates:
        if p and os.path.exists(p) and os.path.getsize(p) > 1000:
            return os.path.abspath(p)

    return None


def get_main_window_video_path(db=None) -> Optional[str]:
    """
    Resolve the path to the main application window background video.
    Checks:
    1. Database custom setting 'main_video_path' if set and valid.
    2. PyInstaller sys._MEIPASS assets directory.
    3. Executable assets / _internal assets directory.
    4. Project root assets directory.
    5. User uploaded asset fallback.
    """
    if db:
        try:
            custom_path = db.get_setting("main_video_path", "")
            if custom_path and os.path.exists(custom_path) and os.path.getsize(custom_path) > 1000:
                return os.path.abspath(custom_path)
        except Exception:
            pass

    # Check packaged/project assets
    candidates = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(os.path.join(sys._MEIPASS, "assets", "main_bg.mp4"))

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.append(os.path.join(exe_dir, "assets", "main_bg.mp4"))
        candidates.append(os.path.join(exe_dir, "_internal", "assets", "main_bg.mp4"))

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(project_root, "assets", "main_bg.mp4"))
    candidates.append(os.path.abspath(os.path.join("assets", "main_bg.mp4")))
    candidates.append(os.path.join(os.getcwd(), "assets", "main_bg.mp4"))

    # Uploaded fallback location
    user_uploaded = r"C:\Users\user\.gemini\antigravity\brain\454746a5-6e6f-4e98-9779-2f5701397e5f\.user_uploaded\media_1795434226856_7d3f384a.mp4"
    candidates.append(user_uploaded)

    for p in candidates:
        if p and os.path.exists(p) and os.path.getsize(p) > 1000:
            return os.path.abspath(p)

    return None


def is_video_bg_available(db=None) -> bool:
    """Check if PyAV and a valid video file are available."""
    try:
        import av
        vpath = get_popup_video_path(db)
        return bool(vpath and os.path.exists(vpath))
    except ImportError:
        return False


def is_main_video_bg_available(db=None) -> bool:
    """Check if PyAV and a valid main window background video are available."""
    try:
        import av
        if db:
            try:
                enabled = db.get_setting("main_video_bg", "true").lower() == "true"
                if not enabled:
                    return False
            except Exception:
                pass
        vpath = get_main_window_video_path(db)
        return bool(vpath and os.path.exists(vpath))
    except ImportError:
        return False


class VideoBackgroundPlayer:
    """
    Efficient, non-blocking video player that loops a background video
    onto a Tkinter Canvas, with optional static alpha glassmorphism overlay.
    """
    def __init__(
        self,
        canvas,
        video_path: str,
        width: int = 560,
        height: int = 570,
        target_fps: int = 30,
        glass_overlay: Optional[Image.Image] = None
    ):
        self.canvas = canvas
        self.video_path = video_path
        self.width = width
        self.height = height
        self.target_fps = target_fps
        self.frame_delay_ms = max(16, int(1000 / target_fps))
        self.glass_overlay = glass_overlay

        self._stop_event = threading.Event()
        self._frame_queue = queue.Queue(maxsize=10)
        self._bg_img_id = None
        self._photo_ref = None
        self._after_id = None
        self._worker_thread: Optional[threading.Thread] = None

    def set_dimensions(self, width: int, height: int):
        """Update canvas dimensions for responsive dynamic video frame scaling."""
        if width > 100 and height > 100:
            self.width = width
            self.height = height

    def _process_frame(self, raw_img: Image.Image) -> Image.Image:
        """Center-crop cover scale frame to canvas dimensions and apply glass overlay."""
        scale = max(self.width / raw_img.width, self.height / raw_img.height)
        sw, sh = int(raw_img.width * scale), int(raw_img.height * scale)
        scaled = raw_img.resize((sw, sh), Image.Resampling.BILINEAR)
        x0 = max(0, (sw - self.width) // 2)
        y0 = max(0, (sh - self.height) // 2)
        cropped = scaled.crop((x0, y0, x0 + self.width, y0 + self.height)).convert("RGBA")

        if self.glass_overlay:
            return Image.alpha_composite(cropped, self.glass_overlay)
        return cropped

    def start(self) -> bool:
        """Initialize canvas image item and launch decoder thread."""
        if not self.video_path or not os.path.exists(self.video_path):
            logger.warning(f"Video file not found: {self.video_path}")
            return False

        try:
            import av
            container = av.open(self.video_path)
            for frame in container.decode(video=0):
                init_img = self._process_frame(frame.to_image())
                self._photo_ref = ImageTk.PhotoImage(init_img)
                self._bg_img_id = self.canvas.create_image(0, 0, image=self._photo_ref, anchor="nw")
                self.canvas.image = self._photo_ref
                self.canvas.tag_lower(self._bg_img_id)
                container.close()
                break
        except Exception as e:
            logger.error(f"Failed to decode initial video frame: {e}")
            return False

        self._worker_thread = threading.Thread(
            target=self._decoder_worker,
            daemon=True,
            name="VideoBgDecoderWorker"
        )
        self._worker_thread.start()
        self._render_loop()
        return True

    def _decoder_worker(self):
        """Background thread continuously decoding video frames into a ring buffer."""
        import av
        while not self._stop_event.is_set():
            try:
                container = av.open(self.video_path)
                stream = container.streams.video[0]
                fps = float(stream.average_rate) if stream.average_rate else 30.0
                step = 2 if fps >= 50.0 else 1

                for idx, frame in enumerate(container.decode(stream)):
                    if self._stop_event.is_set():
                        break
                    if idx % step != 0:
                        continue

                    comp_img = self._process_frame(frame.to_image())

                    while not self._stop_event.is_set():
                        try:
                            self._frame_queue.put(comp_img, timeout=0.04)
                            break
                        except queue.Full:
                            continue

                container.close()
            except Exception as e:
                logger.debug(f"Video decoder iteration: {e}")
                time.sleep(0.3)

    def _render_loop(self):
        """Tick function running on Tkinter UI thread to update Canvas image item."""
        if self._stop_event.is_set():
            return

        try:
            latest = None
            while True:
                try:
                    latest = self._frame_queue.get_nowait()
                except queue.Empty:
                    break

            if latest and self._bg_img_id is not None:
                self._photo_ref = ImageTk.PhotoImage(latest)
                self.canvas.itemconfig(self._bg_img_id, image=self._photo_ref)
                self.canvas.image = self._photo_ref
                self.canvas.tag_lower(self._bg_img_id)
        except Exception:
            pass

        if not self._stop_event.is_set():
            self._after_id = self.canvas.after(self.frame_delay_ms, self._render_loop)

    def stop(self):
        """Cleanly stop worker thread and cancel Tkinter timer."""
        self._stop_event.set()
        if self._after_id:
            try:
                self.canvas.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

        while not self._frame_queue.empty():
            try:
                self._frame_queue.get_nowait()
            except Exception:
                break
