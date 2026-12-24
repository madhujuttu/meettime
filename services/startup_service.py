"""
Startup service for MeetTime on Windows.
Manages launch on Windows startup via the CurrentVersion\\Run registry key.
"""
import os
import sys
import logging

logger = logging.getLogger("MeetTime.Startup")

try:
    import winreg
    WINREG_AVAILABLE = True
except ImportError:
    WINREG_AVAILABLE = False


class StartupService:
    REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
    APP_NAME = "MeetTimeScheduler"

    @classmethod
    def _get_launch_command(cls) -> str:
        """Get the appropriate startup command for script or bundled executable."""
        if getattr(sys, 'frozen', False):
            # Bundled executable
            exe_path = sys.executable
            return f'"{exe_path}" --tray'
        else:
            # Python script execution
            python_exe = sys.executable
            # Find main.py
            main_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
            return f'"{python_exe}" "{main_py}" --tray'

    @classmethod
    def is_startup_enabled(cls) -> bool:
        """Check if MeetTime is registered to run at Windows startup."""
        if not WINREG_AVAILABLE or sys.platform != "win32":
            return False

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.REG_PATH, 0, winreg.KEY_READ) as key:
                try:
                    val, _ = winreg.QueryValueEx(key, cls.APP_NAME)
                    return bool(val)
                except FileNotFoundError:
                    return False
        except Exception as e:
            logger.debug(f"Error reading startup registry key: {e}")
            return False

    @classmethod
    def enable_startup(cls) -> bool:
        """Register MeetTime to run at Windows startup."""
        if not WINREG_AVAILABLE or sys.platform != "win32":
            logger.warning("Startup registry only supported on Windows.")
            return False

        try:
            cmd = cls._get_launch_command()
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, cls.APP_NAME, 0, winreg.REG_SZ, cmd)
            logger.info("MeetTime successfully registered for Windows startup.")
            return True
        except Exception as e:
            logger.error(f"Failed to enable Windows startup: {e}")
            return False

    @classmethod
    def disable_startup(cls) -> bool:
        """Unregister MeetTime from Windows startup."""
        if not WINREG_AVAILABLE or sys.platform != "win32":
            return False

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                try:
                    winreg.DeleteValue(key, cls.APP_NAME)
                    logger.info("MeetTime removed from Windows startup.")
                    return True
                except FileNotFoundError:
                    return True
        except Exception as e:
            logger.error(f"Failed to disable Windows startup: {e}")
            return False
