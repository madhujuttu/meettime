"""
End-to-End automated test scenarios for MeetTime.
Tests all 13 required scenarios from project specifications.
"""
import unittest
import os
import tempfile
import time
from datetime import datetime, date, timedelta

from database.database import DatabaseManager
from database.models import Meeting, MeetingHistory
from scheduler.scheduler import MeetingScheduler, calculate_next_occurrence
from services.browser_service import BrowserService
from services.notification_service import NotificationService
from ui.popup import MeetingPopupDialog
import customtkinter as ctk


class TestE2EScenarios(unittest.TestCase):
    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db.close()
        self.db = DatabaseManager(db_path=self.temp_db.name)
        self.triggered_list = []
        self.scheduler = MeetingScheduler(
            db=self.db,
            on_meeting_trigger=lambda m: self.triggered_list.append(m)
        )
        self.scheduler.start()

    def tearDown(self):
        self.scheduler.shutdown()
        try:
            if os.path.exists(self.temp_db.name):
                os.remove(self.temp_db.name)
        except Exception:
            pass

    def test_scenario_1_and_2_add_and_schedule_at_different_times(self):
        """Scenario 1 & 2: Add Google Meet meetings scheduled at different times."""
        tomorrow_str = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")

        m1 = Meeting(
            meeting_name="Design Review",
            meet_url="https://meet.google.com/abc-defg-hij",
            meeting_date=tomorrow_str,
            meeting_time="10:00"
        )
        m2 = Meeting(
            meeting_name="Architecture Sync",
            meet_url="https://meet.google.com/xyz-uvwx-rst",
            meeting_date=tomorrow_str,
            meeting_time="15:30"
        )

        id1 = self.db.add_meeting(m1)
        id2 = self.db.add_meeting(m2)
        m1.id = id1
        m2.id = id2

        self.scheduler.schedule_meeting(m1)
        self.scheduler.schedule_meeting(m2)

        # Verify in DB
        upcoming = self.db.get_upcoming_meetings()
        self.assertEqual(len(upcoming), 2)
        self.assertEqual(upcoming[0].meeting_time, "10:00")
        self.assertEqual(upcoming[1].meeting_time, "15:30")

    def test_scenario_3_edit_scheduled_meeting(self):
        """Scenario 3: Edit a scheduled meeting."""
        m = Meeting(
            meeting_name="Old Title",
            meet_url="https://meet.google.com/old-link-mtg",
            meeting_date="2026-12-01",
            meeting_time="11:00"
        )
        mid = self.db.add_meeting(m)
        m.id = mid
        self.scheduler.schedule_meeting(m)

        # Edit meeting
        m.meeting_name = "Updated New Title"
        m.meet_url = "https://meet.google.com/new-link-mtg"
        m.meeting_time = "14:00"
        self.db.update_meeting(m)
        self.scheduler.schedule_meeting(m)

        updated = self.db.get_meeting(mid)
        self.assertEqual(updated.meeting_name, "Updated New Title")
        self.assertEqual(updated.meet_url, "https://meet.google.com/new-link-mtg")
        self.assertEqual(updated.meeting_time, "14:00")

    def test_scenario_4_delete_scheduled_meeting(self):
        """Scenario 4: Delete a scheduled meeting."""
        m = Meeting(
            meeting_name="Meeting to Delete",
            meet_url="https://meet.google.com/del-meet-ing",
            meeting_date="2026-12-05",
            meeting_time="12:00"
        )
        mid = self.db.add_meeting(m)
        m.id = mid
        self.scheduler.schedule_meeting(m)

        # Delete
        self.scheduler.cancel_meeting(mid)
        self.db.delete_meeting(mid)

        self.assertIsNone(self.db.get_meeting(mid))
        self.assertIsNone(self.scheduler._scheduler.get_job(self.scheduler._job_id(mid)))

    def test_scenario_5_trigger_countdown_and_history(self):
        """Scenario 5: Trigger countdown workflow and verify auto-open execution."""
        m = Meeting(
            meeting_name="Countdown Test Meeting",
            meet_url="https://meet.google.com/cnd-down-tst",
            meeting_date=date.today().strftime("%Y-%m-%d"),
            meeting_time="10:00",
            countdown_seconds=2
        )
        mid = self.db.add_meeting(m)
        m.id = mid

        root = ctk.CTk()
        root.withdraw()

        opened_records = []
        popup = MeetingPopupDialog(
            parent=root,
            meeting=m,
            db=self.db,
            notification_service=NotificationService()
        )
        # Directly trigger final tick where remaining_seconds hits 0
        popup.remaining_seconds = 0
        popup._tick()
        root.update()

        # Check history recorded
        history = self.db.get_history()
        self.assertGreaterEqual(len(history), 1)
        self.assertEqual(history[0].status, "opened_auto")

        popup._destroy_safe()
        root.destroy()

    def test_scenario_6_open_immediately(self):
        """Scenario 6: User clicks Open Immediately."""
        m = Meeting(
            meeting_name="Immediate Join Test",
            meet_url="https://meet.google.com/imm-join-tst",
            meeting_date=date.today().strftime("%Y-%m-%d"),
            meeting_time="10:00"
        )
        mid = self.db.add_meeting(m)
        m.id = mid

        root = ctk.CTk()
        root.withdraw()

        popup = MeetingPopupDialog(
            parent=root,
            meeting=m,
            db=self.db,
            notification_service=NotificationService()
        )
        # Click Open Now
        popup._on_open_now()
        root.update()

        history = self.db.get_history()
        self.assertTrue(any(h.status == "opened_manual" for h in history))

        popup._destroy_safe()
        root.destroy()

    def test_scenario_7_cancel_automatic_opening(self):
        """Scenario 7: User cancels automatic opening."""
        m = Meeting(
            meeting_name="Cancelled Join Test",
            meet_url="https://meet.google.com/can-join-tst",
            meeting_date=date.today().strftime("%Y-%m-%d"),
            meeting_time="10:00"
        )
        mid = self.db.add_meeting(m)
        m.id = mid

        root = ctk.CTk()
        root.withdraw()

        popup = MeetingPopupDialog(
            parent=root,
            meeting=m,
            db=self.db,
            notification_service=NotificationService()
        )
        # Click Cancel
        popup._on_cancel()
        root.update()

        history = self.db.get_history()
        self.assertTrue(any(h.status == "cancelled" for h in history))

        popup._destroy_safe()
        root.destroy()

    def test_scenario_8_restart_and_recover_schedules(self):
        """Scenario 8: Restart application and recover upcoming schedules."""
        tomorrow_str = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        m = Meeting(
            meeting_name="Persistent Meeting",
            meet_url="https://meet.google.com/per-sist-mtg",
            meeting_date=tomorrow_str,
            meeting_time="16:00",
            status="upcoming",
            is_enabled=1
        )
        mid = self.db.add_meeting(m)

        # Simulate app shutdown
        self.scheduler.shutdown()

        # Start a brand new scheduler instance with the same database
        new_scheduler = MeetingScheduler(db=self.db)
        new_scheduler.start()

        # Verify job was recovered
        job = new_scheduler._scheduler.get_job(new_scheduler._job_id(mid))
        self.assertIsNotNone(job)

        new_scheduler.shutdown()

    def test_scenario_9_minimize_and_scheduling_continues(self):
        """Scenario 9: Minimize / hidden window and verify scheduling continues."""
        now = datetime.now()
        run_dt = now + timedelta(seconds=1)

        m = Meeting(
            meeting_name="Background Trigger Test",
            meet_url="https://meet.google.com/bg-trig-tst",
            meeting_date=run_dt.strftime("%Y-%m-%d"),
            meeting_time=run_dt.strftime("%H:%M")
        )
        mid = self.db.add_meeting(m)

        # Schedule job for 1 second in future
        self.scheduler._scheduler.add_job(
            func=self.scheduler._execute_meeting_trigger,
            trigger="date",
            run_date=run_dt,
            args=[mid],
            id=self.scheduler._job_id(mid)
        )

        time.sleep(1.8)
        self.assertEqual(len(self.triggered_list), 1)
        self.assertEqual(self.triggered_list[0].id, mid)

    def test_scenario_10_recurring_meetings_advancement(self):
        """Scenario 10: Test recurring meeting calculation and advancement."""
        # Daily meeting set to earlier today
        today_str = date.today().strftime("%Y-%m-%d")
        m = Meeting(
            meeting_name="Daily Standup",
            meet_url="https://meet.google.com/std-up-daily",
            meeting_date=today_str,
            meeting_time="08:00",
            recurrence_type="daily"
        )
        mid = self.db.add_meeting(m)
        m.id = mid

        # Trigger meeting
        self.scheduler._execute_meeting_trigger(mid)

        # Check that meeting was advanced to tomorrow 08:00
        updated = self.db.get_meeting(mid)
        tomorrow_str = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.assertEqual(updated.meeting_date, tomorrow_str)
        self.assertEqual(updated.meeting_time, "08:00")
        self.assertEqual(updated.status, "upcoming")

    def test_scenario_11_multiple_meetings_scheduled_close_together(self):
        """Scenario 11: Test multiple meetings scheduled close together without crash."""
        now = datetime.now()
        dt1 = now + timedelta(seconds=1)
        dt2 = now + timedelta(seconds=1.5)

        m1 = Meeting(meeting_name="Close Mtg 1", meet_url="https://meet.google.com/cls-mtg1-tst", meeting_date="2026-11-20", meeting_time="10:00")
        m2 = Meeting(meeting_name="Close Mtg 2", meet_url="https://meet.google.com/cls-mtg2-tst", meeting_date="2026-11-20", meeting_time="10:00")
        id1 = self.db.add_meeting(m1)
        id2 = self.db.add_meeting(m2)

        self.scheduler._scheduler.add_job(
            func=self.scheduler._execute_meeting_trigger,
            trigger="date",
            run_date=dt1,
            args=[id1],
            id=self.scheduler._job_id(id1)
        )
        self.scheduler._scheduler.add_job(
            func=self.scheduler._execute_meeting_trigger,
            trigger="date",
            run_date=dt2,
            args=[id2],
            id=self.scheduler._job_id(id2)
        )

        time.sleep(2.5)
        # Both must trigger
        self.assertEqual(len(self.triggered_list), 2)
        triggered_ids = {m.id for m in self.triggered_list}
        self.assertEqual(triggered_ids, {id1, id2})

    def test_scenario_12_url_and_past_date_validation(self):
        """Scenario 12: Invalid URLs and past dates are rejected."""
        # Invalid URLs
        v1, _, err1 = BrowserService.validate_meet_url("https://zoom.us/12345")
        self.assertFalse(v1)
        self.assertIn("meet.google.com", err1)

        v2, _, err2 = BrowserService.validate_meet_url("not-a-url")
        self.assertFalse(v2)

        # Valid URL
        v3, norm3, _ = BrowserService.validate_meet_url("meet.google.com/abc-defg-hij")
        self.assertTrue(v3)
        self.assertEqual(norm3, "https://meet.google.com/abc-defg-hij")

        # Past meeting date check logic
        past_m = Meeting(
            meeting_name="Past Mtg",
            meet_url="https://meet.google.com/pst-mtg-test",
            meeting_date="2020-01-01",
            meeting_time="10:00"
        )
        self.assertTrue(past_m.is_past())

    def test_scenario_13_clean_exit(self):
        """Scenario 13: Clean exit stops scheduler."""
        self.assertTrue(self.scheduler.is_running())
        self.scheduler.shutdown()
        self.assertFalse(self.scheduler.is_running())


if __name__ == "__main__":
    unittest.main()
