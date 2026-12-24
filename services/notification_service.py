"""
Notification service for MeetTime.
Handles Windows 10/11 native toast notifications and audible alert chimes.
"""
import os
import sys
import logging
import threading

logger = logging.getLogger("MeetTime.Notification")

# Try to import winotify for modern Windows toast notifications
try:
    from winotify import Notification, audio
    WINOTIFY_AVAILABLE = True
except ImportError:
    WINOTIFY_AVAILABLE = False
    logger.warning("winotify not available. Falling back to basic notifications.")

# Windows sound support
try:
    import winsound
    WINSOUND_AVAILABLE = True
except ImportError:
    WINSOUND_AVAILABLE = False


class NotificationService:
    def __init__(self, app_id: str = "MeetTime.Scheduler"):
        self.app_id = app_id
        # Resolve icon path
        self.icon_path = self._find_icon()

    def _find_icon(self) -> str:
        """Find the application icon path for notifications."""
        potential_paths = [
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icon.png"),
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "app_icon.ico"),
        ]
        for p in potential_paths:
            if os.path.exists(p):
                return p
        return ""

    def play_chime(self):
        """Play a modern alert chime in a non-blocking thread."""
        if not WINSOUND_AVAILABLE:
            return

        def _play():
            try:
                # Play Windows Asterisk / Exclamation chime
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception as e:
                logger.debug(f"Failed to play chime: {e}")

        threading.Thread(target=_play, daemon=True).start()

    def show_toast(self, title: str, message: str, launch_url: str = None) -> bool:
        """Display a native Windows 10/11 desktop toast notification."""
        try:
            if WINOTIFY_AVAILABLE:
                toast = Notification(
                    app_id=self.app_id,
                    title=title,
                    msg=message,
                    duration="short",
                    icon=self.icon_path if self.icon_path and os.path.exists(self.icon_path) else None
                )
                if launch_url:
                    toast.set_audio(audio.Reminder, loop=False)
                    # Add an action button to open link directly
                    toast.add_actions(label="Join Meeting Now", launch=launch_url)
                else:
                    toast.set_audio(audio.Default, loop=False)

                toast.show()
                return True
        except Exception as e:
            logger.warning(f"Native toast notification failed: {e}")

        return False
