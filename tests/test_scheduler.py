"""
Unit tests for MeetingScheduler and recurrence logic in MeetTime.
"""
import unittest
import os
import tempfile
import time
from datetime import datetime, date, timedelta

from database.database import DatabaseManager
from database.models import Meeting
from scheduler.scheduler import MeetingScheduler, calculate_next_occurrence


class TestMeetingScheduler(unittest.TestCase):
    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db.close()
        self.db = DatabaseManager(db_path=self.temp_db.name)
        self.triggered_meetings = []
        self.scheduler = MeetingScheduler(
            db=self.db,
            on_meeting_trigger=lambda m: self.triggered_meetings.append(m)
        )

    def tearDown(self):
        self.scheduler.shutdown()
        try:
            if os.path.exists(self.temp_db.name):
                os.remove(self.temp_db.name)
        except Exception:
            pass

    def test_calculate_daily_recurrence(self):
        """Test daily recurrence calculation."""
        base_time = datetime(2026, 11, 20, 10, 0) # 10:00 AM
        m = Meeting(
            meeting_name="Daily Scrum",
            meeting_time="14:00",
            recurrence_type="daily"
        )
        # Next run should be today at 14:00
        next_dt = calculate_next_occurrence(m, after_dt=base_time)
        self.assertIsNotNone(next_dt)
        self.assertEqual(next_dt, datetime(2026, 11, 20, 14, 0))

        # If base_time is 15:00, next run should be tomorrow at 14:00
        next_dt_tomorrow = calculate_next_occurrence(m, after_dt=datetime(2026, 11, 20, 15, 0))
        self.assertEqual(next_dt_tomorrow, datetime(2026, 11, 21, 14, 0))

    def test_calculate_weekly_recurrence(self):
        """Test weekly recurrence calculation."""
        base_time = datetime(2026, 11, 20, 10, 0) # Friday
        m = Meeting(
            meeting_name="Friday Sync",
            meeting_date="2026-11-20",
            meeting_time="09:00",
            recurrence_type="weekly"
        )
        # Since 09:00 has passed on Friday Nov 20, next run should be next Friday Nov 27 at 09:00
        next_dt = calculate_next_occurrence(m, after_dt=base_time)
        self.assertIsNotNone(next_dt)
        self.assertEqual(next_dt, datetime(2026, 11, 27, 9, 0))

    def test_calculate_weekdays_recurrence(self):
        """Test Mon-Fri recurrence calculation."""
        # Test from Friday evening -> should schedule for next Monday
        friday_night = datetime(2026, 11, 20, 18, 0)
        m = Meeting(
            meeting_name="Workday Sync",
            meeting_time="09:00",
            recurrence_type="weekdays"
        )
        next_dt = calculate_next_occurrence(m, after_dt=friday_night)
        self.assertIsNotNone(next_dt)
        # Nov 20 is Fri -> Nov 23 is Mon
        self.assertEqual(next_dt, datetime(2026, 11, 23, 9, 0))

    def test_calculate_custom_recurrence(self):
        """Test custom days recurrence (e.g. Tue, Thu)."""
        base_time = datetime(2026, 11, 20, 10, 0) # Friday
        m = Meeting(
            meeting_name="Tue/Thu Review",
            meeting_time="11:00",
            recurrence_type="custom",
            recurrence_days="Tue,Thu"
        )
        next_dt = calculate_next_occurrence(m, after_dt=base_time)
        self.assertIsNotNone(next_dt)
        # From Friday Nov 20, next is Tuesday Nov 24
        self.assertEqual(next_dt, datetime(2026, 11, 24, 11, 0))

    def test_schedule_and_trigger_execution(self):
        """Test scheduling a meeting 1 second in the future and verifying trigger."""
        self.scheduler.start()
        
        now = datetime.now()
        # Scheduled in 1 second
        run_dt = now + timedelta(seconds=1)
        m = Meeting(
            meeting_name="Quick Trigger Test",
            meet_url="https://meet.google.com/tst-quik-mtg",
            meeting_date=run_dt.strftime("%Y-%m-%d"),
            meeting_time=run_dt.strftime("%H:%M"),
            recurrence_type="none"
        )
        mid = self.db.add_meeting(m)
        m.id = mid

        # Trigger scheduler directly with exact datetime
        self.scheduler._scheduler.add_job(
            func=self.scheduler._execute_meeting_trigger,
            trigger="date",
            run_date=run_dt,
            args=[mid],
            id=self.scheduler._job_id(mid)
        )

        # Wait up to 3 seconds for trigger to execute
        time.sleep(2.0)

        self.assertEqual(len(self.triggered_meetings), 1)
        self.assertEqual(self.triggered_meetings[0].id, mid)
        self.assertEqual(self.triggered_meetings[0].meeting_name, "Quick Trigger Test")

        # Verify status became 'completed'
        updated_m = self.db.get_meeting(mid)
        self.assertEqual(updated_m.status, "completed")

    def test_duplicate_prevention(self):
        """Test that duplicate execution of same meeting at same instant is prevented."""
        m = Meeting(
            meeting_name="Duplicate Test",
            meet_url="https://meet.google.com/dup-prev-mtg",
            meeting_date="2026-11-20",
            meeting_time="10:00",
            status="upcoming",
            is_enabled=1
        )
        mid = self.db.add_meeting(m)

        # Simulate concurrent calls
        self.scheduler._execute_meeting_trigger(mid)
        # Calling immediately again should be no-op because meeting is no longer 'upcoming'
        self.scheduler._execute_meeting_trigger(mid)

        self.assertEqual(len(self.triggered_meetings), 1)


if __name__ == "__main__":
    unittest.main()
