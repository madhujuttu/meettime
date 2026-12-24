"""
Browser and Platform service for MeetTime V2.
Validates multi-platform meeting URLs (Google Meet, Zoom, Microsoft Teams, Web/Custom),
detects platforms, and handles opening in default or specified browsers.
"""
import os
import re
import sys
import subprocess
import webbrowser
import logging
from urllib.parse import urlparse
from typing import Tuple, List, Dict, Optional, Any

logger = logging.getLogger("MeetTime.Browser")


class BrowserService:
    MIC_CAM_MUTE_DISCLAIMER = (
        "Camera and microphone muting is attempted via best-effort URL parameters and is not guaranteed. "
        "Actual camera and microphone states are strictly controlled by browser permissions, user account "
        "preferences, and meeting platform security policies."
    )

    # Common browser executable candidates on Windows
    BROWSER_PATHS: Dict[str, List[str]] = {
        "Google Chrome": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
        ],
        "Microsoft Edge": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
        ],
        "Mozilla Firefox": [
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe"
        ],
        "Brave": [
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe")
        ]
    }

    PLATFORMS = {
        "google_meet": {
            "name": "Google Meet",
            "icon": "📹",
            "badge_color": ("#E0E7FF", "#1E1B4B"),
            "text_color": ("#4338CA", "#A5B4FC"),
            "domains": ["meet.google.com"]
        },
        "zoom": {
            "name": "Zoom",
            "icon": "🔵",
            "badge_color": ("#DBEAFE", "#172554"),
            "text_color": ("#1D4ED8", "#93C5FD"),
            "domains": ["zoom.us"]
        },
        "teams": {
            "name": "Microsoft Teams",
            "icon": "👥",
            "badge_color": ("#EDE9FE", "#2E1065"),
            "text_color": ("#6D28D9", "#C4B5FD"),
            "domains": ["teams.microsoft.com", "teams.live.com"]
        },
        "custom": {
            "name": "Web Meeting",
            "icon": "🔗",
            "badge_color": ("#DCFCE7", "#064E3B"),
            "text_color": ("#15803D", "#86EFAC"),
            "domains": []
        }
    }

    @classmethod
    def detect_platform(cls, url: str) -> str:
        """
        Automatically detect platform from URL hostname.
        Returns: 'google_meet', 'zoom', 'teams', or 'custom'.
        """
        if not url:
            return "google_meet"

        clean_url = url.strip()
        if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
            clean_url = "https://" + clean_url

        try:
            parsed = urlparse(clean_url)
            host = (parsed.hostname or "").lower()
        except Exception:
            return "custom"

        if host == "meet.google.com" or host.endswith(".meet.google.com"):
            return "google_meet"
        elif host == "zoom.us" or host.endswith(".zoom.us"):
            return "zoom"
        elif host in ("teams.microsoft.com", "teams.live.com") or host.endswith(".teams.microsoft.com"):
            return "teams"

        return "custom"

    @classmethod
    def validate_meeting_url(cls, url: str, forced_platform: Optional[str] = None) -> Tuple[bool, str, str, str]:
        """
        Validate and sanitize multi-platform meeting URL.
        Returns: (is_valid, normalized_url, detected_platform, error_message)
        """
        if not url or not isinstance(url, str):
            return False, "", "google_meet", "Meeting URL cannot be empty."

        clean_url = url.strip()

        # Reject dangerous schemes
        lower_url = clean_url.lower()
        if lower_url.startswith("javascript:") or lower_url.startswith("file:") or lower_url.startswith("data:"):
            return False, "", "custom", "Invalid URL scheme. Only HTTP and HTTPS are allowed."

        # Prepend https:// if omitted
        if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
            clean_url = "https://" + clean_url

        try:
            parsed = urlparse(clean_url)
        except Exception as e:
            return False, "", "custom", f"Invalid URL syntax: {e}"

        if parsed.scheme not in ("http", "https"):
            return False, "", "custom", "Only HTTP and HTTPS protocols are supported."

        host = (parsed.hostname or "").lower()
        if not host:
            return False, "", "custom", "URL must include a valid domain name."
        if "." not in host and host != "localhost":
            return False, "", "custom", "URL domain must contain a valid host name."

        # Detect platform
        detected = cls.detect_platform(clean_url)
        platform_key = forced_platform if (forced_platform and forced_platform != "auto") else detected

        # Platform specific checks
        path = parsed.path.strip("/")
        if platform_key == "google_meet":
            if not (host == "meet.google.com" or host.endswith(".meet.google.com")):
                return False, "", platform_key, "Google Meet URLs must be on meet.google.com."
            if not path:
                return False, "", platform_key, "Google Meet URL must include a meeting room code."

        elif platform_key == "zoom":
            if not (host == "zoom.us" or host.endswith(".zoom.us")):
                return False, "", platform_key, "Zoom URLs must be on zoom.us."
            if not path:
                return False, "", platform_key, "Zoom URL must include a meeting ID or room path."

        elif platform_key == "teams":
            if not (host in ("teams.microsoft.com", "teams.live.com") or host.endswith(".teams.microsoft.com")):
                return False, "", platform_key, "Microsoft Teams URLs must be on teams.microsoft.com."
            if not path:
                return False, "", platform_key, "Teams URL must include a meeting path."

        # Reconstruct normalized URL (forces https)
        normalized = f"https://{host}/{path}"
        if parsed.query:
            normalized += f"?{parsed.query}"

        return True, normalized, platform_key, ""

    @classmethod
    def validate_meet_url(cls, url: str) -> Tuple[bool, str, str]:
        """
        Backward compatible validator specifically for Google Meet URLs.
        Returns: (is_valid, normalized_url, error_message)
        """
        valid, normalized, platform_key, err = cls.validate_meeting_url(url, forced_platform="google_meet")
        return valid, normalized, err

    @classmethod
    def get_platform_info(cls, platform_key: str) -> Dict[str, Any]:
        """Retrieve styling and metadata for a platform."""
        key = (platform_key or "google_meet").lower()
        return cls.PLATFORMS.get(key, cls.PLATFORMS["custom"])

    @classmethod
    def get_available_browsers(cls) -> List[str]:
        """Return list of detected available browsers."""
        browsers = ["Default System"]
        for name, paths in cls.BROWSER_PATHS.items():
            for path in paths:
                if os.path.exists(path):
                    browsers.append(name)
                    break
        return browsers

    @classmethod
    def _get_browser_exe(cls, browser_choice: str) -> str:
        """Find executable for specified browser choice."""
        if browser_choice in cls.BROWSER_PATHS:
            for path in cls.BROWSER_PATHS[browser_choice]:
                if os.path.exists(path):
                    return path
        return ""

    @classmethod
    def get_direct_launch_url(cls, url: str, mute_media_attempt: bool = False) -> str:
        """
        Prepare direct launch URL, optionally adding URL parameters for Google Meet
        to attempt disabling camera and microphone on entry where supported.

        Important Notice:
        URL parameters (such as hs=179 / authuser) provide a best-effort landing page parameter.
        Actual device state (camera & microphone) is governed by browser device permissions,
        Google Meet user account settings, and meeting policies. Disabling is NOT guaranteed.
        Access controls, waiting rooms, and authentication are never bypassed.
        """
        if not url:
            return ""

        valid, safe_url, plat, _ = cls.validate_meeting_url(url)
        if not valid:
            return url

        if mute_media_attempt and plat == "google_meet":
            separator = "&" if "?" in safe_url else "?"
            if "hs=" not in safe_url:
                return f"{safe_url}{separator}hs=179"

        return safe_url

    @classmethod
    def open_url(
        cls,
        url: str,
        browser_choice: str = "Default System",
        mute_media_attempt: bool = False,
        auto_click_join: Optional[bool] = None,
        meeting_name: str = ""
    ) -> bool:
        """
        Safely launch the given meeting URL in the selected or system default browser.
        Optionally applies best-effort camera/mic muting parameters for Google Meet.
        Optionally initiates AutoJoinService watcher to detect and click 'Join now' or 'Ask to join'.
        """
        valid, safe_url, plat, err = cls.validate_meeting_url(url)
        if not valid:
            logger.error(f"Cannot open invalid URL '{url}': {err}")
            return False

        target_url = cls.get_direct_launch_url(safe_url, mute_media_attempt=mute_media_attempt)
        logger.info(f"Opening meeting link: {target_url} with browser: {browser_choice}")

        opened = False
        try:
            if browser_choice != "Default System":
                exe_path = cls._get_browser_exe(browser_choice)
                if exe_path and os.path.exists(exe_path):
                    subprocess.Popen([exe_path, target_url], shell=False)
                    opened = True
                else:
                    logger.warning(f"Browser '{browser_choice}' not found. Falling back to default browser.")

            if not opened and sys.platform == "win32":
                try:
                    os.startfile(target_url)
                    logger.info(f"Opened target URL via Windows os.startfile: {target_url}")
                    opened = True
                except Exception as e_start:
                    logger.warning(f"os.startfile failed, falling back to webbrowser: {e_start}")

            if not opened:
                webbrowser.open(target_url, new=2)
                opened = True

        except Exception as e:
            logger.error(f"Failed to open browser: {e}")
            try:
                if sys.platform == "win32":
                    os.system(f'start "" "{target_url}"')
                    opened = True
            except Exception as e2:
                logger.error(f"Emergency Windows start failed: {e2}")

        if opened:
            # Check if auto_click_join should be initiated
            should_autojoin = False
            if auto_click_join is not None:
                should_autojoin = bool(auto_click_join)
            else:
                try:
                    from database.database import DatabaseManager
                    db = DatabaseManager()
                    should_autojoin = db.get_setting("auto_click_join", "true").lower() == "true"
                except Exception:
                    should_autojoin = True

            if should_autojoin:
                try:
                    from services.auto_join_service import AutoJoinService
                    AutoJoinService.start_watcher(
                        url=target_url,
                        platform=plat,
                        meeting_name=meeting_name
                    )
                except Exception as e_watch:
                    logger.debug(f"Could not trigger AutoJoinService watcher: {e_watch}")

        return opened
