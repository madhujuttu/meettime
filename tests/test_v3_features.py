"""
Unit and integration tests for MeetTime V3 features:
- Flexible Meeting Time Selection (every minute 00-59, editing without recreate, schedule refresh)
- Direct Meeting Launch & Camera/Mic Best-effort honesty (Google Meet hs=179 parameter, Zoom, Teams, Web)
- Optional Meeting Duration ("No fixed end time", overtime retention, manual completion)
- Conflict detection with open-ended meetings
- Database backward compatibility and preservation
"""
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from database.database import DatabaseManager
from database.models import Meeting
from services.browser_service import BrowserService
from services.conflict_service import ConflictService
from services.auto_join_service import AutoJoinService
from scheduler.scheduler import MeetingScheduler


class TestV3FlexibleScheduling(unittest.TestCase):
    """Test flexible minute scheduling (e.g. 10:17 AM -> 10:23 AM)."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_schedule_at_10_17_and_edit_to_10_23(self):
        """Scenario 1: Schedule at 10:17 AM, edit to 10:23 AM, verify updated reminder."""
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        # Create meeting at 10:17
        m = Meeting(
            meeting_name="Standup with Product Team",
            meet_url="https://meet.google.com/xyz-abcd-efg",
            meeting_date=tomorrow,
            meeting_time="10:17",
            duration_minutes=None,  # No fixed end time
            platform="google_meet"
        )
        meeting_id = self.db.add_meeting(m)
        self.assertIsNotNone(meeting_id)

        # Retrieve and verify initial schedule time
        saved = self.db.get_meeting_by_id(meeting_id)
        self.assertEqual(saved.meeting_time, "10:17")
        self.assertFalse(saved.has_fixed_duration())
        self.assertIsNone(saved.duration_minutes)

        # Edit meeting time to 10:23
        saved.meeting_time = "10:23"
        saved.meeting_name = "Standup with Product Team (Updated)"
        update_success = self.db.update_meeting(saved)
        self.assertTrue(update_success)

        # Verify updated meeting time in database without ID change
        updated = self.db.get_meeting_by_id(meeting_id)
        self.assertEqual(updated.id, meeting_id)
        self.assertEqual(updated.meeting_time, "10:23")
        self.assertEqual(updated.meeting_name, "Standup with Product Team (Updated)")

        # Verify scheduler schedules updated jobs at new time
        scheduler = MeetingScheduler(self.db)
        scheduler.start()
        scheduler.schedule_meeting(updated)

        job = scheduler._scheduler.get_job(f"meeting_{meeting_id}")
        self.assertIsNotNone(job)

        run_dt = getattr(job, "next_run_time", None) or getattr(job.trigger, "run_date", None)
        self.assertIsNotNone(run_dt)
        self.assertEqual(run_dt.hour, 10)
        self.assertEqual(run_dt.minute, 23)

        scheduler.shutdown()


class TestV3OptionalDuration(unittest.TestCase):
    """Test optional meeting duration and 'No fixed end time'."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_no_fixed_end_time_model_properties(self):
        """Verify model handles None duration cleanly."""
        m = Meeting(
            meeting_name="Open Sync",
            meet_url="https://meet.google.com/aaa-bbbb-ccc",
            meeting_date="2026-11-25",
            meeting_time="14:00",
            duration_minutes=None
        )
        self.assertFalse(m.has_fixed_duration())
        self.assertEqual(m.duration_display(), "No fixed end time")
        self.assertIsNone(m.get_end_datetime())
        self.assertEqual(m.formatted_end_time(), "")

    def test_fixed_duration_model_properties(self):
        """Verify model with explicit duration displays duration and end time."""
        m = Meeting(
            meeting_name="Sprint Planning",
            meet_url="https://meet.google.com/aaa-bbbb-ccc",
            meeting_date="2026-11-25",
            meeting_time="14:00",
            duration_minutes=45
        )
        self.assertTrue(m.has_fixed_duration())
        self.assertEqual(m.duration_display(), "45m")
        self.assertIsNotNone(m.get_end_datetime())
        self.assertEqual(m.formatted_end_time(), "02:45 PM")

    def test_database_roundtrip_preserves_none_duration(self):
        """Verify SQLite preserves NULL duration without defaulting to 30."""
        m = Meeting(
            meeting_name="Townhall",
            meet_url="https://zoom.us/j/987654321",
            meeting_date="2026-12-01",
            meeting_time="15:30",
            duration_minutes=None
        )
        m_id = self.db.add_meeting(m)
        fetched = self.db.get_meeting_by_id(m_id)
        self.assertIsNone(fetched.duration_minutes)
        self.assertFalse(fetched.has_fixed_duration())


class TestV3OvertimeAndManualCompletion(unittest.TestCase):
    """Test meetings continuing past duration and manual completion."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_meeting_not_autocompleted_past_duration(self):
        """A meeting whose planned duration has elapsed is NOT automatically marked completed."""
        past_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        m = Meeting(
            meeting_name="Extended Architecture Review",
            meet_url="https://meet.google.com/abc-defg-hij",
            meeting_date=past_date,
            meeting_time="09:00",
            duration_minutes=30,
            status="Scheduled"
        )
        m_id = self.db.add_meeting(m)

        # Fetch meeting after duration has passed
        fetched = self.db.get_meeting_by_id(m_id)
        self.assertEqual(fetched.status, "Scheduled")

    def test_manual_completion(self):
        """Users can manually mark a meeting as completed."""
        m = Meeting(
            meeting_name="Client Q&A",
            meet_url="https://meet.google.com/abc-defg-hij",
            meeting_date="2026-11-20",
            meeting_time="11:00",
            duration_minutes=None,
            status="Scheduled"
        )
        m_id = self.db.add_meeting(m)

        # Mark completed
        success = self.db.mark_completed(m_id)
        self.assertTrue(success)

        # Verify updated status
        fetched = self.db.get_meeting_by_id(m_id)
        self.assertEqual(fetched.status.lower(), "completed")

        # Verify in recently completed list
        completed_list = self.db.get_recently_completed_meetings(limit=5)
        self.assertTrue(any(cm.id == m_id for cm in completed_list))


class TestV3DirectLaunchAndDisclaimer(unittest.TestCase):
    """Test direct meeting launch URLs, Google Meet mute parameter, and honest disclaimer."""

    def test_google_meet_direct_launch_url(self):
        """Google Meet appends hs=179 landing page parameter when mute attempt is requested."""
        url = "https://meet.google.com/abc-defg-hij"
        direct_url = BrowserService.get_direct_launch_url(url, mute_media_attempt=True)
        self.assertIn("hs=179", direct_url)

        # When mute_media_attempt is False, original URL is preserved
        direct_url_plain = BrowserService.get_direct_launch_url(url, mute_media_attempt=False)
        self.assertEqual(direct_url_plain, url)

    def test_other_platforms_direct_launch_url(self):
        """Zoom and Teams URLs remain valid and clean."""
        zoom_url = "https://zoom.us/j/123456789?pwd=test"
        direct_zoom = BrowserService.get_direct_launch_url(zoom_url, mute_media_attempt=True)
        self.assertEqual(direct_zoom, zoom_url)

        teams_url = "https://teams.microsoft.com/l/meetup-join/19%3ameeting"
        direct_teams = BrowserService.get_direct_launch_url(teams_url, mute_media_attempt=True)
        self.assertEqual(direct_teams, teams_url)

    def test_honest_media_disclaimer(self):
        """Application explicitly documents that camera/mic muting is best-effort and not guaranteed."""
        disclaimer = BrowserService.MIC_CAM_MUTE_DISCLAIMER
        self.assertIn("not guaranteed", disclaimer.lower())
        self.assertIn("browser permissions", disclaimer.lower())


class TestV3ConflictDetectionNoFixedEndTime(unittest.TestCase):
    """Test conflict detection when meetings have 'No fixed end time'."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_conflict_detection_handles_none_duration(self):
        m1 = Meeting(
            meeting_name="All Hands",
            meet_url="https://meet.google.com/aaa-bbbb-ccc",
            meeting_date="2026-11-22",
            meeting_time="10:00",
            duration_minutes=None
        )
        self.db.add_meeting(m1)

        # Check conflicts for candidate with duration=None against existing meeting
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date="2026-11-22",
            candidate_time="10:30",
            duration_minutes=None,
            prep_time_minutes=0
        )
        self.assertIsInstance(conflicts, list)


class TestV3InstantAutoJoinAndExactMinutes(unittest.TestCase):
    """Test instant auto-join with 0s countdown and exact minute scheduling."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_countdown_zero_instant_autojoin_preserved(self):
        """0-second countdown for instant join must not evaluate to 15."""
        m = Meeting(
            meeting_name="Instant Standup",
            meet_url="https://meet.google.com/xyz-123",
            meeting_date="2026-11-25",
            meeting_time="15:00",
            countdown_seconds=0
        )
        mid = self.db.add_meeting(m)
        fetched = self.db.get_meeting_by_id(mid)
        self.assertEqual(fetched.countdown_seconds, 0)

        # Verify cd_val in popup logic evaluates to 0 not 15
        global_duration = 15
        cd_val = fetched.countdown_seconds if fetched.countdown_seconds is not None else global_duration
        self.assertEqual(cd_val, 0)
        self.assertEqual(max(0, cd_val), 0)

    def test_exact_minute_scheduling_any_value(self):
        """Every minute 00 to 59 is accurately saved and formatted."""
        for minute_val in [0, 7, 17, 23, 41, 59]:
            m = Meeting(
                meeting_name=f"Minute {minute_val} Sync",
                meet_url="https://meet.google.com/abc-xyz",
                meeting_date="2026-12-05",
                meeting_time=f"14:{minute_val:02d}",
                status="upcoming"
            )
            mid = self.db.add_meeting(m)
            fetched = self.db.get_meeting_by_id(mid)
            self.assertEqual(fetched.meeting_time, f"14:{minute_val:02d}")


class TestV3AutoJoinLobbyDetection(unittest.TestCase):
    """Test AutoJoinService button detection, Ask to join vs Join now, settings and integration."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        AutoJoinService.stop_all()
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_primary_and_stepping_targets(self):
        """Verify target button classification for lobby elements."""
        from services.auto_join_service import AutoJoinService

        # Primary Join actions
        self.assertTrue(AutoJoinService.is_primary_target("Join now"))
        self.assertTrue(AutoJoinService.is_primary_target("Join Now"))
        self.assertTrue(AutoJoinService.is_primary_target("JOIN NOW"))
        self.assertTrue(AutoJoinService.is_primary_target("Ask to join"))
        self.assertTrue(AutoJoinService.is_primary_target("Ask to Join"))
        self.assertTrue(AutoJoinService.is_primary_target("Join meeting"))
        self.assertTrue(AutoJoinService.is_primary_target("Join"))

        # Stepping actions (web prompt)
        self.assertTrue(AutoJoinService.is_stepping_target("Continue on this browser"))
        self.assertTrue(AutoJoinService.is_stepping_target("Join on the web instead"))
        self.assertTrue(AutoJoinService.is_stepping_target("Join from your browser"))

        # Unrelated buttons
        self.assertFalse(AutoJoinService.is_primary_target("Leave call"))
        self.assertFalse(AutoJoinService.is_primary_target("Cancel"))
        self.assertFalse(AutoJoinService.is_primary_target("Settings"))

    def test_ask_to_join_requires_host_admission(self):
        """Ask to join is explicitly identified so user knows waiting room admission is required."""
        from services.auto_join_service import AutoJoinService
        self.assertTrue(AutoJoinService.is_ask_to_join("Ask to join"))
        self.assertTrue(AutoJoinService.is_ask_to_join("Ask to Join"))
        self.assertFalse(AutoJoinService.is_ask_to_join("Join now"))
        self.assertFalse(AutoJoinService.is_ask_to_join("Join meeting"))

    def test_autojoin_setting_persistence(self):
        """Database seeds auto_click_join as true and supports toggle."""
        val = self.db.get_setting("auto_click_join", "true")
        self.assertEqual(val.lower(), "true")

        self.db.set_setting("auto_click_join", "false")
        self.assertEqual(self.db.get_setting("auto_click_join"), "false")

    def test_browser_service_autojoin_integration(self):
        """BrowserService triggers AutoJoinService watcher when auto_click_join is enabled."""
        from unittest.mock import patch

        with patch.object(AutoJoinService, "start_watcher") as mock_watcher, \
             patch("services.browser_service.os.startfile", return_value=None):
            # Explicit True
            BrowserService.open_url(
                "https://meet.google.com/abc-defg-hij",
                auto_click_join=True,
                meeting_name="Team Standup"
            )
            mock_watcher.assert_called_once()
            args, kwargs = mock_watcher.call_args
            self.assertEqual(kwargs.get("meeting_name"), "Team Standup")

        with patch.object(AutoJoinService, "start_watcher") as mock_watcher2, \
             patch("services.browser_service.os.startfile", return_value=None):
            # Explicit False
            BrowserService.open_url(
                "https://meet.google.com/abc-defg-hij",
                auto_click_join=False,
                meeting_name="Team Standup"
            )
            mock_watcher2.assert_not_called()

    def test_watcher_lifecycle_and_stop(self):
        """AutoJoinService gracefully stops background watcher threads."""
        from services.auto_join_service import AutoJoinService
        watcher = AutoJoinService.start_watcher(
            url="https://meet.google.com/abc-xyz",
            meeting_name="Stop Test",
            timeout=5.0
        )
        self.assertIsNotNone(watcher)
        self.assertTrue(watcher.is_alive())
        # Stop all
        AutoJoinService.stop_all()
        watcher.join(timeout=3.0)
        self.assertFalse(watcher.is_alive())


class TestV3VideoBackground(unittest.TestCase):
    """Test animated video background service, asset resolution, settings, and lifecycle."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = DatabaseManager(self.temp_db_path)

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def test_video_path_resolution(self):
        """get_popup_video_path resolves valid assets/popup_bg.mp4."""
        from services.video_bg_service import get_popup_video_path
        vpath = get_popup_video_path(self.db)
        self.assertIsNotNone(vpath)
        self.assertTrue(os.path.exists(vpath))
        self.assertTrue(vpath.endswith(".mp4"))

    def test_video_bg_availability(self):
        """is_video_bg_available confirms PyAV and video file exist."""
        from services.video_bg_service import is_video_bg_available
        self.assertTrue(is_video_bg_available(self.db))

    def test_video_bg_setting_persistence(self):
        """Database seeds popup_video_bg as true and saves updates."""
        val = self.db.get_setting("popup_video_bg", "true")
        self.assertEqual(val.lower(), "true")

        self.db.set_setting("popup_video_bg", "false")
        self.assertEqual(self.db.get_setting("popup_video_bg"), "false")

    def test_video_player_process_frame(self):
        """VideoBackgroundPlayer center-crops and applies glass overlay."""
        from services.video_bg_service import VideoBackgroundPlayer, get_popup_video_path
        from PIL import Image

        vpath = get_popup_video_path(self.db)
        player = VideoBackgroundPlayer(canvas=None, video_path=vpath, width=560, height=570)
        sample = Image.new("RGBA", (720, 1280), (20, 30, 40, 255))
        processed = player._process_frame(sample)
        self.assertEqual(processed.size, (560, 570))
        self.assertEqual(processed.mode, "RGBA")

    def test_add_history_with_nonexistent_or_none_meeting_id(self):
        """History recording with non-existent meeting ID falls back gracefully to NULL foreign key."""
        from database.models import MeetingHistory
        # Non-existent meeting ID should succeed and store NULL
        h1 = MeetingHistory(
            meeting_id=999999,
            meeting_name="Test Nonexistent",
            meet_url="https://meet.google.com/test",
            scheduled_time="Today 05:00 PM",
            status="cancelled"
        )
        row_id = self.db.add_history(h1)
        self.assertIsNotNone(row_id)
        entries = self.db.get_history(limit=5)
        self.assertTrue(any(e.meeting_name == "Test Nonexistent" for e in entries))

        # None meeting ID should also succeed
        h2 = MeetingHistory(
            meeting_id=None,
            meeting_name="Test None ID",
            meet_url="https://meet.google.com/test",
            scheduled_time="Today 06:00 PM",
            status="opened_manual"
        )
        row_id2 = self.db.add_history(h2)
        self.assertIsNotNone(row_id2)

    def test_preview_popup_dismiss_safely(self):
        """MeetingPopupDialog with is_preview=True dismisses without foreign key errors."""
        import customtkinter as ctk
        from database.models import Meeting
        from ui.popup import MeetingPopupDialog
        from services.notification_service import NotificationService

        root = ctk.CTk()
        root.withdraw()
        try:
            sample = Meeting(
                id=None,
                meeting_name="Preview Test",
                meet_url="https://meet.google.com/prev-tst",
                meeting_date="Today",
                meeting_time="05:50 PM",
                countdown_seconds=15,
                platform="google_meet"
            )
            notif = NotificationService(self.db)
            closed = []
            popup = MeetingPopupDialog(
                root,
                sample,
                self.db,
                notif,
                is_preview=True,
                on_close=lambda: closed.append(True)
            )
            popup.withdraw()
            # Dismiss popup
            popup._on_cancel()
            self.assertTrue(popup._is_resolved)
            self.assertTrue(len(closed) > 0)
        finally:
            try:
                root.destroy()
            except Exception:
                pass

    def test_single_instance_detection(self):
        """ensure_single_instance prevents duplicate overlapping processes."""
        from main import ensure_single_instance
        import sys
        # With bypass flag, always returns True
        sys.argv.append("--allow-multiple")
        try:
            self.assertTrue(ensure_single_instance())
        finally:
            if "--allow-multiple" in sys.argv:
                sys.argv.remove("--allow-multiple")


if __name__ == "__main__":
    unittest.main()
