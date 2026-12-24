"""
Unit and integration tests for MeetTime V2 features:
- Multi-platform meeting detection & validation (Google Meet, Zoom, Teams, Web)
- Conflict detection (direct overlap, partial overlap, prep time clashes)
- Preparation workspace models (Agenda/Notes, Checklist Tasks, File Attachments)
- Meeting analytics and attendance metrics
- Local attachment service
"""
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from database.database import DatabaseManager
from database.models import Meeting, MeetingNotes, MeetingTask, MeetingAttachment, MeetingHistory
from services.browser_service import BrowserService
from services.conflict_service import ConflictService
from services.attachment_service import AttachmentService


class TestV2MultiPlatform(unittest.TestCase):
    """Test multi-platform URL detection and validation."""

    def test_platform_detection(self):
        cases = [
            ("https://meet.google.com/abc-defg-hij", "google_meet"),
            ("http://meet.google.com/xyz-1234", "google_meet"),
            ("meet.google.com/test-room", "google_meet"),
            ("https://zoom.us/j/1234567890?pwd=xyz", "zoom"),
            ("http://us04web.zoom.us/j/987654321", "zoom"),
            ("zoom.us/myroom", "zoom"),
            ("https://teams.microsoft.com/l/meetup-join/19%3ameeting", "teams"),
            ("https://teams.live.com/meet/12345", "teams"),
            ("https://app.chime.aws/meetings/12345", "custom"),
            ("https://custom.company.org/meeting/abc", "custom")
        ]
        for url, expected_plat in cases:
            detected = BrowserService.detect_platform(url)
            self.assertEqual(detected, expected_plat, f"Failed detection for {url}")

    def test_multiplatform_url_validation_valid(self):
        cases = [
            ("https://meet.google.com/abc-defg-hij", "google_meet", "https://meet.google.com/abc-defg-hij"),
            ("https://zoom.us/j/123456789", "zoom", "https://zoom.us/j/123456789"),
            ("zoom.us/j/123456789", "zoom", "https://zoom.us/j/123456789"),
            ("https://teams.microsoft.com/l/meetup-join/test", "teams", "https://teams.microsoft.com/l/meetup-join/test"),
            ("https://mycompany.webex.com/meet/user", "custom", "https://mycompany.webex.com/meet/user"),
        ]
        for url, exp_plat, exp_norm in cases:
            valid, norm, plat, err = BrowserService.validate_meeting_url(url)
            self.assertTrue(valid, f"Expected valid for {url}: {err}")
            self.assertEqual(plat, exp_plat)
            self.assertEqual(norm, exp_norm)
            self.assertEqual(err, "")

    def test_multiplatform_url_validation_invalid(self):
        cases = [
            ("", "Meeting URL cannot be empty."),
            ("javascript:alert(1)", "Invalid URL scheme."),
            ("file:///C:/test.exe", "Invalid URL scheme."),
            ("not-a-domain", "URL domain must contain a valid host name."),
            ("https://", "URL must include a valid domain name."),
        ]
        for url, err_substr in cases:
            valid, _, _, err = BrowserService.validate_meeting_url(url)
            self.assertFalse(valid, f"Expected invalid for {url}")
            self.assertIn(err_substr, err)

    def test_platform_metadata(self):
        for plat in ["google_meet", "zoom", "teams", "custom"]:
            info = BrowserService.get_platform_info(plat)
            self.assertIn("name", info)
            self.assertIn("icon", info)
            self.assertIn("badge_color", info)
            self.assertIn("text_color", info)


class TestV2ConflictDetection(unittest.TestCase):
    """Test meeting conflict detection engine."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        self.db = DatabaseManager(self.temp_db_path)
        self.today_str = datetime.now().strftime("%Y-%m-%d")

        # Create 2 existing meetings
        self.m1 = Meeting(
            meeting_name="Team Standup",
            meet_url="https://meet.google.com/abc-defg-hij",
            meeting_date=self.today_str,
            meeting_time="10:00",
            duration_minutes=60,  # 10:00 - 11:00
            prep_time_minutes=5,
            is_enabled=True,
            status="upcoming"
        )
        self.m1_id = self.db.add_meeting(self.m1)

        self.m2 = Meeting(
            meeting_name="Client Review",
            meet_url="https://zoom.us/j/123456789",
            meeting_date=self.today_str,
            meeting_time="14:00",
            duration_minutes=45,  # 14:00 - 14:45
            prep_time_minutes=10,
            is_enabled=True,
            status="upcoming"
        )
        self.m2_id = self.db.add_meeting(self.m2)

    def tearDown(self):
        try:
            os.close(self.temp_db_fd)
            if os.path.exists(self.temp_db_path):
                os.remove(self.temp_db_path)
        except Exception:
            pass

    def test_no_conflict(self):
        # 11:30 - 12:30 (starts after Meeting 1 ends, ends before Meeting 2 starts)
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=self.today_str,
            candidate_time="11:30",
            duration_minutes=60,
            prep_time_minutes=5
        )
        self.assertEqual(len(conflicts), 0)

    def test_exact_overlap(self):
        # 10:00 - 11:00 overlaps exactly with Meeting 1
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=self.today_str,
            candidate_time="10:00",
            duration_minutes=60,
            prep_time_minutes=5
        )
        self.assertTrue(len(conflicts) > 0)
        self.assertEqual(conflicts[0].conflict_type, "overlap")

    def test_partial_overlap_starts_inside(self):
        # 10:30 - 11:30 overlaps with Meeting 1 (10:00 - 11:00)
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=self.today_str,
            candidate_time="10:30",
            duration_minutes=60,
            prep_time_minutes=5
        )
        self.assertTrue(len(conflicts) > 0)
        self.assertEqual(conflicts[0].conflict_type, "overlap")

    def test_prep_time_collision(self):
        # Meeting 1 ends at 11:00. New meeting at 11:05 with 15 min prep time.
        # Prep starts at 10:50, while Meeting 1 is still ongoing!
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=self.today_str,
            candidate_time="11:05",
            duration_minutes=30,
            prep_time_minutes=15
        )
        self.assertTrue(len(conflicts) > 0)
        self.assertEqual(conflicts[0].conflict_type, "insufficient_prep")

    def test_exclude_self_in_edit_mode(self):
        # Editing Meeting 1 should not flag conflict with itself
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=self.today_str,
            candidate_time="10:00",
            duration_minutes=60,
            prep_time_minutes=5,
            exclude_meeting_id=self.m1_id
        )
        self.assertEqual(len(conflicts), 0)


class TestV2WorkspaceAndAttachments(unittest.TestCase):
    """Test preparation workspace database CRUD and attachment handling."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        self.db = DatabaseManager(self.temp_db_path)
        # Create a test meeting
        self.meeting = Meeting(
            meeting_name="V2 Architecture Review",
            meet_url="https://meet.google.com/v2-arch-test",
            meeting_date="2026-12-01",
            meeting_time="11:00",
            duration_minutes=60,
            prep_time_minutes=15,
            platform="google_meet",
            priority="High"
        )
        self.meeting_id = self.db.add_meeting(self.meeting)
        self.assertIsNotNone(self.meeting_id)

    def tearDown(self):
        try:
            os.close(self.temp_db_fd)
            if os.path.exists(self.temp_db_path):
                os.remove(self.temp_db_path)
        except Exception:
            pass

    def test_meeting_notes_crud(self):
        # Initially notes should be empty
        notes = self.db.get_meeting_notes(self.meeting_id)
        self.assertIsNone(notes)

        # Save notes
        new_notes = MeetingNotes(
            meeting_id=self.meeting_id,
            agenda="1. Performance benchmarks\n2. Memory profile",
            personal_notes="Remember to bring architecture diagrams.",
            discussion_points="Discuss database indexes."
        )
        self.db.save_meeting_notes(new_notes)

        # Retrieve notes
        notes = self.db.get_meeting_notes(self.meeting_id)
        self.assertIsNotNone(notes)
        self.assertEqual(notes.meeting_id, self.meeting_id)
        self.assertIn("Performance benchmarks", notes.agenda)
        self.assertIn("architecture diagrams", notes.personal_notes)
        self.assertIn("database indexes", notes.discussion_points)

        # Update notes
        notes.agenda = "Updated Agenda"
        self.db.save_meeting_notes(notes)
        updated = self.db.get_meeting_notes(self.meeting_id)
        self.assertEqual(updated.agenda, "Updated Agenda")

    def test_checklist_tasks_crud(self):
        # Add 3 tasks
        t1 = MeetingTask(meeting_id=self.meeting_id, task_title="Prepare slides")
        t2 = MeetingTask(meeting_id=self.meeting_id, task_title="Review PR #42")
        t3 = MeetingTask(meeting_id=self.meeting_id, task_title="Check attendee list")

        t1_id = self.db.add_meeting_task(t1)
        t2_id = self.db.add_meeting_task(t2)
        t3_id = self.db.add_meeting_task(t3)

        tasks = self.db.get_meeting_tasks(self.meeting_id)
        self.assertEqual(len(tasks), 3)
        self.assertFalse(tasks[0].is_completed)

        # Toggle completion
        self.db.toggle_meeting_task(t1_id)
        updated_tasks = self.db.get_meeting_tasks(self.meeting_id)
        t1_upd = next(t for t in updated_tasks if t.id == t1_id)
        self.assertTrue(t1_upd.is_completed)

        # Delete task
        self.db.delete_meeting_task(t3_id)
        remaining = self.db.get_meeting_tasks(self.meeting_id)
        self.assertEqual(len(remaining), 2)

    def test_attachments_crud_and_validation(self):
        # Create a temp file to simulate attachment
        temp_file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        temp_file.write(b"%PDF-1.4 simulated pdf content")
        temp_file.close()

        try:
            # Validate extension
            self.assertTrue(AttachmentService.is_allowed_extension(temp_file.name))

            # Add attachment via AttachmentService
            success, att, err = AttachmentService.add_attachment(
                db=self.db,
                meeting_id=self.meeting_id,
                file_path=temp_file.name
            )
            self.assertTrue(success, f"Add attachment failed: {err}")
            self.assertIsNotNone(att)
            self.assertEqual(att.file_name, os.path.basename(temp_file.name))

            # Retrieve attachments
            attachments = self.db.get_meeting_attachments(self.meeting_id)
            self.assertEqual(len(attachments), 1)
            self.assertEqual(attachments[0].file_name, os.path.basename(temp_file.name))
            self.assertTrue(attachments[0].exists_on_disk())

            # Delete attachment
            AttachmentService.delete_attachment(self.db, att.id)
            self.assertEqual(len(self.db.get_meeting_attachments(self.meeting_id)), 0)

        finally:
            if os.path.exists(temp_file.name):
                os.remove(temp_file.name)

    def test_attachment_validation_rejects_unsupported(self):
        temp_exe = tempfile.NamedTemporaryFile(suffix=".exe", delete=False)
        temp_exe.close()
        try:
            self.assertFalse(AttachmentService.is_allowed_extension(temp_exe.name))
            success, att, err = AttachmentService.add_attachment(
                db=self.db,
                meeting_id=self.meeting_id,
                file_path=temp_exe.name
            )
            self.assertFalse(success)
            self.assertIn("Unsupported file type", err)
        finally:
            if os.path.exists(temp_exe.name):
                os.remove(temp_exe.name)


class TestV2Analytics(unittest.TestCase):
    """Test meeting analytics generation and attendance marking."""

    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        self.db = DatabaseManager(self.temp_db_path)

        # Create multiple meetings with various platforms and statuses
        meetings_data = [
            ("M1", "https://meet.google.com/aaa", "2026-11-20", "09:00", 60, "google_meet", "completed", "Attended"),
            ("M2", "https://zoom.us/j/111", "2026-11-20", "11:00", 30, "zoom", "completed", "Attended"),
            ("M3", "https://teams.microsoft.com/l/meet/222", "2026-11-20", "14:00", 45, "teams", "completed", "Missed"),
            ("M4", "https://meet.google.com/bbb", "2026-11-21", "10:00", 60, "google_meet", "upcoming", "Pending"),
            ("M5", "https://custom.com/meet", "2026-11-22", "16:00", 30, "custom", "cancelled", "Cancelled"),
        ]

        for name, url, dt, tm, dur, plat, status, att_status in meetings_data:
            m = Meeting(
                meeting_name=name,
                meet_url=url,
                meeting_date=dt,
                meeting_time=tm,
                duration_minutes=dur,
                platform=plat,
                status=status,
                attended_status=att_status,
                is_enabled=True
            )
            m_id = self.db.add_meeting(m)
            if status == "completed":
                self.db.add_history(MeetingHistory(
                    meeting_id=m_id,
                    meeting_name=name,
                    meet_url=url,
                    scheduled_time=f"{dt} {tm}",
                    launch_time=f"{dt} {tm}",
                    status="opened_auto",
                    notes="Auto launched"
                ))

    def tearDown(self):
        try:
            os.close(self.temp_db_fd)
            if os.path.exists(self.temp_db_path):
                os.remove(self.temp_db_path)
        except Exception:
            pass

    def test_analytics_metrics(self):
        analytics = self.db.get_analytics_data()

        self.assertEqual(analytics["total_scheduled"], 5)
        self.assertEqual(analytics["launched"], 3)
        self.assertEqual(analytics["attended"], 2)
        self.assertEqual(analytics["missed"], 1)
        self.assertEqual(analytics["cancelled"], 1)

        # Total hours = (60 + 30 + 45 + 60 + 30) / 60 = 225 / 60 = 3.75 -> rounded to 3.8
        self.assertEqual(analytics["total_hours"], 3.8)

        # Platform counts
        self.assertEqual(analytics["platform_dist"]["google_meet"], 2)
        self.assertEqual(analytics["platform_dist"]["zoom"], 1)
        self.assertEqual(analytics["platform_dist"]["teams"], 1)
        self.assertEqual(analytics["platform_dist"]["custom"], 1)

    def test_mark_attendance(self):
        # Create an upcoming meeting
        m = Meeting(
            meeting_name="Daily Sync",
            meet_url="https://meet.google.com/sync",
            meeting_date="2026-11-20",
            meeting_time="17:00",
            duration_minutes=30,
            status="upcoming",
            attended_status="Pending"
        )
        m_id = self.db.add_meeting(m)

        # Mark attended
        self.db.mark_attendance(m_id, "Attended")
        updated = self.db.get_meeting_by_id(m_id)
        self.assertEqual(updated.attended_status.capitalize(), "Attended")
        self.assertEqual(updated.status, "completed")

        # Mark missed
        self.db.mark_attendance(m_id, "Missed")
        updated = self.db.get_meeting_by_id(m_id)
        self.assertEqual(updated.attended_status.capitalize(), "Missed")


if __name__ == "__main__":
    unittest.main()
