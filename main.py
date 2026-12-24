"""
MeetTime – Smart Google Meet Scheduler
Main Application Entry Point.
"""
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
import ctypes
from ctypes import wintypes

# Add project root to sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import DatabaseManager
from ui.main_window import MainWindow

MUTEX_NAME = "Local\\MeetTime_SingleInstance_App_Mutex_v1"


def enable_dpi_awareness():
    """Enable Windows Per-Monitor DPI awareness so UI coordinates match physical display."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def ensure_single_instance() -> bool:
    """
    Ensure only one instance of MeetTime runs at any time across the system.
    If another instance is already running (whether python or .exe), bring its window
    to the foreground and return False to exit this duplicate instance cleanly.
    """
    if "--allow-multiple" in sys.argv or sys.platform != "win32":
        return True

    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        last_error = kernel32.GetLastError()
        # 183 = ERROR_ALREADY_EXISTS
        if last_error == 183:
            logging.warning("Another instance of MeetTime is already running! Focusing existing instance and exiting.")
            try:
                # 1. Signal restore event in case existing instance is minimized or hidden in tray
                restore_event_name = "Local\\MeetTime_Restore_Event_v1"
                h_event = kernel32.OpenEventW(0x0002, False, restore_event_name)  # EVENT_MODIFY_STATE
                if h_event:
                    kernel32.SetEvent(h_event)
                    kernel32.CloseHandle(h_event)

                # 2. Find and restore main window
                APP_TITLE = "MeetTime V3 – Smart Meeting Scheduler"
                hwnd = user32.FindWindowW(None, APP_TITLE)
                if not hwnd:
                    hwnd = user32.FindWindowW(None, "MeetTime – Smart Google Meet Scheduler")

                if not hwnd:
                    found = []
                    def _enum(h, lparam):
                        buf = (ctypes.c_wchar * 260)()
                        user32.GetWindowTextW(h, buf, 260)
                        if "MeetTime" in buf.value:
                            found.append(h)
                            return False
                        return True
                    cb = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(_enum)
                    user32.EnumWindows(cb, 0)
                    if found:
                        hwnd = found[0]

                if hwnd:
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    user32.SetForegroundWindow(hwnd)
                    user32.BringWindowToTop(hwnd)
            except Exception as e_foc:
                logging.debug(f"Could not focus existing window: {e_foc}")
            return False

        # Store mutex reference on sys to prevent garbage collection
        sys._meettime_single_instance_mutex = mutex
        return True
    except Exception as e_mut:
        logging.debug(f"Mutex creation notice: {e_mut}")
        return True


def setup_logging():
    """Configure structured console and file logging with multi-directory fallback."""
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)

    # Candidate directories for logs
    candidates = []
    if getattr(sys, 'frozen', False):
        if os.environ.get("LOCALAPPDATA"):
            candidates.append(os.path.join(os.environ["LOCALAPPDATA"], "MeetTime", "logs"))
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "logs"))
        candidates.append(os.path.join(os.path.expanduser("~"), ".meettime", "logs"))
    candidates.append(os.path.join(PROJECT_ROOT, "logs"))

    for log_dir in candidates:
        try:
            os.makedirs(log_dir, exist_ok=True)
            log_file = os.path.join(log_dir, "meettime.log")
            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8"
            )
            file_handler.setFormatter(formatter)
            file_handler.setLevel(logging.DEBUG)
            root_logger.addHandler(file_handler)
            break
        except Exception:
            continue

    logging.info("==========================================")
    logging.info(" Starting MeetTime Application ")
    logging.info("==========================================")


def main():
    enable_dpi_awareness()
    setup_logging()

    # Prevent duplicate overlapping instances (python vs exe)
    if not ensure_single_instance():
        sys.exit(0)

    try:
        # Initialize SQLite database
        db = DatabaseManager()

        # Create main window
        app = MainWindow(db)

        # Check if started minimized to tray (e.g. via Windows startup)
        if "--tray" in sys.argv or "--minimized" in sys.argv:
            logging.info("Started with --tray flag. Launching minimized.")
            app.withdraw()

        # Run UI event loop
        app.mainloop()

    except Exception as e:
        logging.critical(f"Unhandled exception during app execution: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
