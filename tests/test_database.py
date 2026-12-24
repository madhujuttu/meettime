"""
Unit tests for DatabaseManager and models in MeetTime.
"""
import unittest
import os
import tempfile
from datetime import datetime, date, timedelta

from database.database import DatabaseManager
from database.models import Meeting, MeetingHistory


class TestDatabaseManager(unittest.TestCase):
    def setUp(self):
        # Create temporary file for database testing
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db.close()
        self.db = DatabaseManager(db_path=self.temp_db.name)

    def tearDown(self):
        # Remove temporary database file
        try:
            if os.path.exists(self.temp_db.name):
                os.remove(self.temp_db.name)
        except Exception:
            pass

    def test_init_settings(self):
        """Test default settings are seeded on creation."""
        settings = self.db.get_all_settings()
        self.assertIn("countdown_duration", settings)
        self.assertEqual(settings["countdown_duration"], "15")
        self.assertEqual(settings["theme"], "Dark")
        self.assertEqual(settings["auto_open"], "true")

    def test_add_and_get_meeting(self):
        """Test inserting a meeting and retrieving it."""
        m = Meeting(
            meeting_name="Team Standup",
            meet_url="https://meet.google.com/abc-defg-hij",
            description="Daily sync",
            meeting_date=date.today().strftime("%Y-%m-%d"),
            meeting_time="10:00",
            recurrence_type="daily",
            countdown_seconds=15
        )
        new_id = self.db.add_meeting(m)
        self.assertIsNotNone(new_id)
        self.assertGreater(new_id, 0)

        retrieved = self.db.get_meeting(new_id)
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.meeting_name, "Team Standup")
        self.assertEqual(retrieved.meet_url, "https://meet.google.com/abc-defg-hij")
        self.assertEqual(retrieved.recurrence_type, "daily")
        self.assertEqual(retrieved.is_enabled, 1)
        self.assertEqual(retrieved.status, "upcoming")

    def test_update_meeting(self):
        """Test updating an existing meeting."""
        m = Meeting(
            meeting_name="Sprint Planning",
            meet_url="https://meet.google.com/xyz-uvwx-rst",
            meeting_date="2026-12-01",
            meeting_time="14:00"
        )
        mid = self.db.add_meeting(m)
        m.id = mid
        m.meeting_name = "Sprint Planning (Rescheduled)"
        m.meeting_time = "15:00"

        success = self.db.update_meeting(m)
        self.assertTrue(success)

        retrieved = self.db.get_meeting(mid)
        self.assertEqual(retrieved.meeting_name, "Sprint Planning (Rescheduled)")
        self.assertEqual(retrieved.meeting_time, "15:00")

    def test_delete_meeting(self):
        """Test deleting a meeting."""
        m = Meeting(
            meeting_name="One-off Meeting",
            meet_url="https://meet.google.com/one-off-mtg",
            meeting_date="2026-12-02",
            meeting_time="11:00"
        )
        mid = self.db.add_meeting(m)
        self.assertIsNotNone(self.db.get_meeting(mid))

        deleted = self.db.delete_meeting(mid)
        self.assertTrue(deleted)
        self.assertIsNone(self.db.get_meeting(mid))

    def test_toggle_enabled(self):
        """Test toggling enabled status."""
        m = Meeting(
            meeting_name="Weekly All-Hands",
            meet_url="https://meet.google.com/all-hand-mtg",
            meeting_date="2026-12-05",
            meeting_time="16:00"
        )
        mid = self.db.add_meeting(m)
        self.assertEqual(self.db.get_meeting(mid).is_enabled, 1)

        self.db.toggle_meeting_enabled(mid)
        self.assertEqual(self.db.get_meeting(mid).is_enabled, 0)

        self.db.toggle_meeting_enabled(mid)
        self.assertEqual(self.db.get_meeting(mid).is_enabled, 1)

    def test_meeting_history(self):
        """Test recording meeting launch history."""
        m = Meeting(
            meeting_name="Client Demo",
            meet_url="https://meet.google.com/cli-demo-mtg",
            meeting_date="2026-12-10",
            meeting_time="09:00"
        )
        mid = self.db.add_meeting(m)

        history_entry = MeetingHistory(
            meeting_id=mid,
            meeting_name=m.meeting_name,
            meet_url=m.meet_url,
            scheduled_time="2026-12-10 09:00",
            launch_time=datetime.now().isoformat(),
            status="opened_auto",
            notes="Opened automatically after 15s countdown."
        )
        hid = self.db.add_history(history_entry)
        self.assertIsNotNone(hid)

        history_list = self.db.get_history(limit=10)
        self.assertEqual(len(history_list), 1)
        self.assertEqual(history_list[0].status, "opened_auto")
        self.assertEqual(history_list[0].meeting_id, mid)

    def test_dashboard_stats(self):
        """Test dashboard statistics calculation."""
        today_str = date.today().strftime("%Y-%m-%d")
        tomorrow_str = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")

        # Add today meeting
        self.db.add_meeting(Meeting(
            meeting_name="Today Meeting",
            meet_url="https://meet.google.com/tod-ayyy-mtg",
            meeting_date=today_str,
            meeting_time="23:59",
            status="upcoming",
            is_enabled=1
        ))

        # Add tomorrow meeting
        self.db.add_meeting(Meeting(
            meeting_name="Tomorrow Meeting",
            meet_url="https://meet.google.com/tom-orrr-mtg",
            meeting_date=tomorrow_str,
            meeting_time="10:00",
            status="upcoming",
            is_enabled=1
        ))

        # Add completed meeting
        self.db.add_meeting(Meeting(
            meeting_name="Completed Meeting",
            meet_url="https://meet.google.com/com-plet-mtg",
            meeting_date="2026-01-01",
            meeting_time="10:00",
            status="completed",
            is_enabled=1
        ))

        stats = self.db.get_dashboard_stats()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["upcoming"], 2)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["today"], 1)
        self.assertIsNotNone(stats["next_meeting"])


if __name__ == "__main__":
    unittest.main()
