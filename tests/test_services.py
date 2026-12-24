"""
Unit tests for services in MeetTime: BrowserService, NotificationService, StartupService.
"""
import unittest
from services.browser_service import BrowserService
from services.notification_service import NotificationService
from services.startup_service import StartupService


class TestServices(unittest.TestCase):
    def test_url_validation_valid(self):
        """Test valid Google Meet URLs."""
        test_cases = [
            ("https://meet.google.com/abc-defg-hij", "https://meet.google.com/abc-defg-hij"),
            ("http://meet.google.com/abc-defg-hij", "https://meet.google.com/abc-defg-hij"),
            ("meet.google.com/xyz-uvwx-rst", "https://meet.google.com/xyz-uvwx-rst"),
            ("meet.google.com/abc-defg-hij?authuser=0", "https://meet.google.com/abc-defg-hij?authuser=0"),
            ("https://meet.google.com/room123", "https://meet.google.com/room123"),
        ]

        for input_url, expected_normalized in test_cases:
            valid, norm, err = BrowserService.validate_meet_url(input_url)
            self.assertTrue(valid, f"Failed for valid URL {input_url}: {err}")
            self.assertEqual(norm, expected_normalized)
            self.assertEqual(err, "")

    def test_url_validation_invalid(self):
        """Test invalid or untrusted URLs."""
        test_cases = [
            "",
            "   ",
            "not-a-url",
            "https://zoom.us/j/123456789",
            "https://teams.microsoft.com/l/meetup-join/123",
            "https://google.com",
            "https://meet.google.com/",
            "https://meet.google.com",
            "javascript:alert(1)",
            "file:///C:/windows/system32/cmd.exe",
            "https://attacker.com/meet.google.com/abc-defg-hij",
            "https://meet.google.com.malicious.org/abc-defg-hij"
        ]

        for input_url in test_cases:
            valid, norm, err = BrowserService.validate_meet_url(input_url)
            self.assertFalse(valid, f"Expected invalid for {input_url}, but got valid: {norm}")
            self.assertNotEqual(err, "")

    def test_available_browsers(self):
        """Test browser detection returns at least 'Default System'."""
        browsers = BrowserService.get_available_browsers()
        self.assertIsInstance(browsers, list)
        self.assertIn("Default System", browsers)

    def test_notification_service_init(self):
        """Test NotificationService initialization and non-crashing chime."""
        notifier = NotificationService()
        self.assertIsNotNone(notifier.app_id)
        # Should not raise exception
        notifier.play_chime()

    def test_startup_service(self):
        """Test StartupService check runs without throwing exception."""
        # Check should succeed and return boolean
        is_enabled = StartupService.is_startup_enabled()
        self.assertIsInstance(is_enabled, bool)


if __name__ == "__main__":
    unittest.main()
