"""
Database manager for MeetTime V2 using SQLite.
Handles connection, safe schema migrations, CRUD operations, transactions,
meeting notes, pre-meeting tasks, document attachments, and analytics.
"""
import os
import sqlite3
import threading
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from .models import Meeting, MeetingHistory, MeetingNotes, MeetingTask, MeetingAttachment


class DatabaseManager:
    _instance = None
    _lock = threading.Lock()

    def __init__(self, db_path: Optional[str] = None):
        """Initialize database manager with specified or default path."""
        if db_path:
            self.db_path = db_path
        else:
            # Check environment variable first
            env_db = os.environ.get("MEETTIME_DB_PATH")
            if env_db:
                self.db_path = env_db
            else:
                base_dir = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
                local_app_db = os.path.join(base_dir, "MeetTime", "meettime.db")
                project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                project_db = os.path.join(project_dir, "meettime.db")
                home_db = os.path.join(os.path.expanduser("~"), ".meettime", "meettime.db")

                chosen = None
                for candidate in [local_app_db, project_db, home_db]:
                    try:
                        c_dir = os.path.dirname(os.path.abspath(candidate))
                        os.makedirs(c_dir, exist_ok=True)
                        test_conn = sqlite3.connect(candidate, timeout=2.0)
                        test_conn.execute("CREATE TABLE IF NOT EXISTS _test_check (id INT);")
                        test_conn.commit()
                        test_conn.close()
                        chosen = candidate
                        break
                    except Exception:
                        continue
                self.db_path = chosen or project_db

        # Ensure directory exists
        db_dir = os.path.dirname(os.path.abspath(self.db_path))
        os.makedirs(db_dir, exist_ok=True)

        self._db_lock = threading.RLock()
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        """Create and return a new SQLite connection configured with Row factory."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=20.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")  # Fast concurrent reads/writes
        return conn

    def init_db(self):
        """Create required tables, perform safe migrations, and seed default settings."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # 1. Base Meetings table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS meetings (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meeting_name TEXT NOT NULL,
                        meet_url TEXT NOT NULL,
                        description TEXT,
                        meeting_date TEXT NOT NULL,
                        meeting_time TEXT NOT NULL,
                        recurrence_type TEXT DEFAULT 'none',
                        recurrence_days TEXT DEFAULT '',
                        countdown_seconds INTEGER DEFAULT 15,
                        is_enabled INTEGER DEFAULT 1,
                        status TEXT DEFAULT 'upcoming',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                """)

                # Safe Migration: Check and add V2 columns to meetings
                cursor.execute("PRAGMA table_info(meetings);")
                existing_cols = {row["name"] for row in cursor.fetchall()}

                v2_columns = {
                    "platform": "TEXT DEFAULT 'google_meet'",
                    "duration_minutes": "INTEGER DEFAULT 30",
                    "prep_time_minutes": "INTEGER DEFAULT 0",
                    "priority": "TEXT DEFAULT 'normal'",
                    "attended_status": "TEXT DEFAULT 'none'",
                    "custom_reminder_minutes": "INTEGER DEFAULT 0"
                }

                for col_name, col_def in v2_columns.items():
                    if col_name not in existing_cols:
                        cursor.execute(f"ALTER TABLE meetings ADD COLUMN {col_name} {col_def};")

                # Indexes for meetings
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_meeting_date ON meetings(meeting_date, meeting_time);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_meeting_status ON meetings(status);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_meeting_enabled ON meetings(is_enabled);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_meeting_platform ON meetings(platform);")

                # 2. Meeting History table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS meeting_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meeting_id INTEGER,
                        meeting_name TEXT,
                        meet_url TEXT,
                        scheduled_time TEXT,
                        launch_time TEXT NOT NULL,
                        status TEXT NOT NULL,
                        notes TEXT,
                        FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE SET NULL
                    );
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_launch ON meeting_history(launch_time);")

                # 3. Meeting Notes table (V2)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS meeting_notes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meeting_id INTEGER NOT NULL UNIQUE,
                        agenda TEXT DEFAULT '',
                        personal_notes TEXT DEFAULT '',
                        discussion_points TEXT DEFAULT '',
                        updated_at TEXT NOT NULL,
                        FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
                    );
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_notes_meeting_id ON meeting_notes(meeting_id);")

                # 4. Meeting Tasks checklist table (V2)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS meeting_tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meeting_id INTEGER NOT NULL,
                        task_title TEXT NOT NULL,
                        is_completed INTEGER DEFAULT 0,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
                    );
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_meeting_id ON meeting_tasks(meeting_id);")

                # 5. Meeting Attachments table (V2)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS meeting_attachments (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meeting_id INTEGER NOT NULL,
                        file_name TEXT NOT NULL,
                        file_path TEXT NOT NULL,
                        file_type TEXT DEFAULT '',
                        file_size INTEGER DEFAULT 0,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
                    );
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_attachments_meeting_id ON meeting_attachments(meeting_id);")

                # 6. Settings table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS settings (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        setting_key TEXT UNIQUE NOT NULL,
                        setting_value TEXT NOT NULL
                    );
                """)

                # Seed default settings
                default_settings = {
                    "countdown_duration": "15",
                    "sound_enabled": "true",
                    "auto_open": "true",
                    "auto_click_join": "true",
                    "popup_video_bg": "true",
                    "start_with_windows": "false",
                    "minimize_to_tray": "true",
                    "close_to_tray": "true",
                    "default_browser": "Default System",
                    "theme": "Dark",
                    "time_format": "12-hour",
                    "default_prep_time": "5",
                    "default_meeting_duration": "30"
                }

                for key, val in default_settings.items():
                    cursor.execute("""
                        INSERT OR IGNORE INTO settings (setting_key, setting_value)
                        VALUES (?, ?);
                    """, (key, val))

                conn.commit()

    # ---------------- Meetings CRUD ----------------

    def add_meeting(self, meeting: Meeting) -> int:
        """Add a new meeting to the database. Returns newly created id."""
        now_iso = datetime.now().isoformat()
        meeting.created_at = now_iso
        meeting.updated_at = now_iso
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO meetings (
                        meeting_name, meet_url, description, meeting_date,
                        meeting_time, recurrence_type, recurrence_days,
                        countdown_seconds, is_enabled, status, created_at, updated_at,
                        platform, duration_minutes, prep_time_minutes, priority,
                        attended_status, custom_reminder_minutes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    meeting.meeting_name.strip(),
                    meeting.meet_url.strip(),
                    meeting.description.strip(),
                    meeting.meeting_date.strip(),
                    meeting.meeting_time.strip(),
                    meeting.recurrence_type,
                    meeting.recurrence_days,
                    meeting.countdown_seconds,
                    meeting.is_enabled,
                    meeting.status,
                    meeting.created_at,
                    meeting.updated_at,
                    meeting.platform or "google_meet",
                    meeting.duration_minutes if (meeting.duration_minutes and meeting.duration_minutes > 0) else None,
                    meeting.prep_time_minutes or 0,
                    meeting.priority or "normal",
                    meeting.attended_status or "none",
                    meeting.custom_reminder_minutes or 0
                ))
                conn.commit()
                meeting.id = cursor.lastrowid
                return cursor.lastrowid

    def update_meeting(self, meeting: Meeting) -> bool:
        """Update an existing meeting."""
        if not meeting.id:
            return False
        meeting.updated_at = datetime.now().isoformat()
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE meetings SET
                        meeting_name = ?,
                        meet_url = ?,
                        description = ?,
                        meeting_date = ?,
                        meeting_time = ?,
                        recurrence_type = ?,
                        recurrence_days = ?,
                        countdown_seconds = ?,
                        is_enabled = ?,
                        status = ?,
                        updated_at = ?,
                        platform = ?,
                        duration_minutes = ?,
                        prep_time_minutes = ?,
                        priority = ?,
                        attended_status = ?,
                        custom_reminder_minutes = ?
                    WHERE id = ?
                """, (
                    meeting.meeting_name.strip(),
                    meeting.meet_url.strip(),
                    meeting.description.strip(),
                    meeting.meeting_date.strip(),
                    meeting.meeting_time.strip(),
                    meeting.recurrence_type,
                    meeting.recurrence_days,
                    meeting.countdown_seconds,
                    meeting.is_enabled,
                    meeting.status,
                    meeting.updated_at,
                    meeting.platform or "google_meet",
                    meeting.duration_minutes if (meeting.duration_minutes and meeting.duration_minutes > 0) else None,
                    meeting.prep_time_minutes or 0,
                    meeting.priority or "normal",
                    meeting.attended_status or "none",
                    meeting.custom_reminder_minutes or 0,
                    meeting.id
                ))
                conn.commit()
                return cursor.rowcount > 0

    def delete_meeting(self, meeting_id: int) -> bool:
        """Delete a meeting by id."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
                conn.commit()
                return cursor.rowcount > 0

    def get_meeting(self, meeting_id: int) -> Optional[Meeting]:
        """Fetch a single meeting by id."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
                row = cursor.fetchone()
                if row:
                    return Meeting.from_row(row)
                return None

    def get_meeting_by_id(self, meeting_id: int) -> Optional[Meeting]:
        """Alias for get_meeting."""
        return self.get_meeting(meeting_id)

    def get_all_meetings(self) -> List[Meeting]:
        """Retrieve all meetings sorted chronologically."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM meetings ORDER BY meeting_date ASC, meeting_time ASC")
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def get_upcoming_meetings(self, limit: Optional[int] = None) -> List[Meeting]:
        """Get enabled upcoming meetings sorted chronologically."""
        query = """
            SELECT * FROM meetings
            WHERE is_enabled = 1 AND status = 'upcoming'
            ORDER BY meeting_date ASC, meeting_time ASC
        """
        if limit and limit > 0:
            query += f" LIMIT {int(limit)}"
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query)
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def get_today_meetings(self) -> List[Meeting]:
        """Get meetings scheduled for today."""
        today_str = date.today().strftime("%Y-%m-%d")
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE meeting_date = ?
                    ORDER BY meeting_time ASC
                """, (today_str,))
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def get_completed_meetings(self) -> List[Meeting]:
        """Get meetings marked completed or missed."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE status IN ('completed', 'missed')
                    ORDER BY meeting_date DESC, meeting_time DESC
                """)
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def get_recently_completed_meetings(self, limit: int = 5) -> List[Meeting]:
        """Fetch recently completed or attended meetings for Dashboard display."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE status = 'completed' OR attended_status = 'Attended'
                    ORDER BY updated_at DESC, meeting_date DESC, meeting_time DESC
                    LIMIT ?
                """, (limit,))
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def mark_completed(self, meeting_id: int) -> bool:
        """Manually mark a meeting as completed."""
        return self.set_meeting_status(meeting_id, "completed")

    def get_meetings_by_date(self, date_str: str) -> List[Meeting]:
        """Get meetings scheduled for a specific date (YYYY-MM-DD)."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE meeting_date = ?
                    ORDER BY meeting_time ASC
                """, (date_str,))
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def get_meetings_by_date_range(self, start_date: str, end_date: str) -> List[Meeting]:
        """Get meetings between two dates inclusive."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE meeting_date BETWEEN ? AND ?
                    ORDER BY meeting_date ASC, meeting_time ASC
                """, (start_date, end_date))
                rows = cursor.fetchall()
                return [Meeting.from_row(row) for row in rows]

    def toggle_meeting_enabled(self, meeting_id: int) -> bool:
        """Toggle enabled status of a meeting."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE meetings
                    SET is_enabled = CASE WHEN is_enabled = 1 THEN 0 ELSE 1 END,
                        updated_at = ?
                    WHERE id = ?
                """, (datetime.now().isoformat(), meeting_id))
                conn.commit()
                return cursor.rowcount > 0

    def set_meeting_status(self, meeting_id: int, status: str) -> bool:
        """Update meeting status ('upcoming', 'completed', 'missed', 'cancelled')."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE meetings
                    SET status = ?, updated_at = ?
                    WHERE id = ?
                """, (status, datetime.now().isoformat(), meeting_id))
                conn.commit()
                return cursor.rowcount > 0

    def set_meeting_attended(self, meeting_id: int, attended: bool) -> bool:
        """Mark meeting as attended or unattended."""
        att_str = "attended" if attended else "unattended"
        return self.mark_attendance(meeting_id, att_str)

    def mark_attendance(self, meeting_id: int, status: str) -> bool:
        """
        Mark meeting attendance status ('Attended', 'Missed', 'Pending', etc.).
        If marked attended, sets status to 'completed'.
        """
        status_val = (status or "").strip().capitalize()
        status_lower = status_val.lower()
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE meetings
                    SET attended_status = ?,
                        status = CASE WHEN ? = 'attended' THEN 'completed' ELSE status END,
                        updated_at = ?
                    WHERE id = ?
                """, (status_val, status_lower, datetime.now().isoformat(), meeting_id))
                conn.commit()
                return cursor.rowcount > 0

    # ---------------- Meeting Preparation Notes ----------------

    def get_meeting_notes(self, meeting_id: int) -> Optional[MeetingNotes]:
        """Retrieve preparation notes for a meeting."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM meeting_notes WHERE meeting_id = ?", (meeting_id,))
                row = cursor.fetchone()
                if row:
                    return MeetingNotes.from_row(row)
                return None

    def save_meeting_notes(self, notes: MeetingNotes) -> bool:
        """Insert or update notes for a meeting."""
        now_iso = datetime.now().isoformat()
        notes.updated_at = now_iso
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO meeting_notes (meeting_id, agenda, personal_notes, discussion_points, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(meeting_id) DO UPDATE SET
                        agenda = excluded.agenda,
                        personal_notes = excluded.personal_notes,
                        discussion_points = excluded.discussion_points,
                        updated_at = excluded.updated_at
                """, (
                    notes.meeting_id,
                    notes.agenda,
                    notes.personal_notes,
                    notes.discussion_points,
                    notes.updated_at
                ))
                conn.commit()
                return True

    # ---------------- Meeting Preparation Tasks ----------------

    def get_meeting_tasks(self, meeting_id: int) -> List[MeetingTask]:
        """Retrieve preparation tasks for a meeting."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM meeting_tasks WHERE meeting_id = ? ORDER BY id ASC", (meeting_id,))
                rows = cursor.fetchall()
                return [MeetingTask.from_row(row) for row in rows]

    def add_meeting_task(self, task: MeetingTask) -> int:
        """Add a preparation checklist task."""
        now_iso = datetime.now().isoformat()
        task.created_at = now_iso
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO meeting_tasks (meeting_id, task_title, is_completed, created_at)
                    VALUES (?, ?, ?, ?)
                """, (task.meeting_id, task.task_title.strip(), task.is_completed, task.created_at))
                conn.commit()
                task.id = cursor.lastrowid
                return cursor.lastrowid

    def toggle_meeting_task(self, task_id: int) -> bool:
        """Toggle is_completed for a task."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE meeting_tasks
                    SET is_completed = CASE WHEN is_completed = 1 THEN 0 ELSE 1 END
                    WHERE id = ?
                """, (task_id,))
                conn.commit()
                return cursor.rowcount > 0

    def delete_meeting_task(self, task_id: int) -> bool:
        """Delete a preparation task."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM meeting_tasks WHERE id = ?", (task_id,))
                conn.commit()
                return cursor.rowcount > 0

    # ---------------- Document Attachments ----------------

    def get_meeting_attachments(self, meeting_id: int) -> List[MeetingAttachment]:
        """Fetch all attachments for a meeting."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM meeting_attachments WHERE meeting_id = ? ORDER BY id ASC", (meeting_id,))
                rows = cursor.fetchall()
                return [MeetingAttachment.from_row(row) for row in rows]

    def add_meeting_attachment(self, attachment: MeetingAttachment) -> int:
        """Record an attachment metadata for a meeting."""
        now_iso = datetime.now().isoformat()
        attachment.created_at = now_iso
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO meeting_attachments (meeting_id, file_name, file_path, file_type, file_size, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    attachment.meeting_id,
                    attachment.file_name,
                    attachment.file_path,
                    attachment.file_type,
                    attachment.file_size,
                    attachment.created_at
                ))
                conn.commit()
                attachment.id = cursor.lastrowid
                return cursor.lastrowid

    def delete_meeting_attachment(self, attachment_id: int) -> bool:
        """Remove an attachment reference."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM meeting_attachments WHERE id = ?", (attachment_id,))
                conn.commit()
                return cursor.rowcount > 0

    # ---------------- Meeting History ----------------

    def add_history(self, history: MeetingHistory) -> int:
        """Record meeting trigger/launch event in history."""
        if not history.launch_time:
            history.launch_time = datetime.now().isoformat()
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Validate meeting_id against foreign key to avoid integrity crashes
                valid_meeting_id = None
                if history.meeting_id is not None:
                    try:
                        cursor.execute("SELECT id FROM meetings WHERE id = ?", (history.meeting_id,))
                        if cursor.fetchone():
                            valid_meeting_id = history.meeting_id
                    except Exception:
                        valid_meeting_id = None

                cursor.execute("""
                    INSERT INTO meeting_history (
                        meeting_id, meeting_name, meet_url, scheduled_time, launch_time, status, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    valid_meeting_id,
                    history.meeting_name,
                    history.meet_url,
                    history.scheduled_time,
                    history.launch_time,
                    history.status,
                    history.notes
                ))
                conn.commit()
                history.id = cursor.lastrowid
                return cursor.lastrowid

    def get_history(self, limit: int = 50) -> List[MeetingHistory]:
        """Fetch recent meeting launch history."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM meeting_history
                    ORDER BY launch_time DESC
                    LIMIT ?
                """, (limit,))
                rows = cursor.fetchall()
                return [MeetingHistory.from_row(row) for row in rows]

    # ---------------- Settings ----------------

    def get_setting(self, key: str, default: str = "") -> str:
        """Get setting value by key with fallback."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT setting_value FROM settings WHERE setting_key = ?", (key,))
                row = cursor.fetchone()
                if row:
                    return row["setting_value"]
                return default

    def set_setting(self, key: str, value: str) -> bool:
        """Insert or update setting key-value pair."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO settings (setting_key, setting_value)
                    VALUES (?, ?)
                    ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
                """, (key, str(value)))
                conn.commit()
                return True

    def get_all_settings(self) -> Dict[str, str]:
        """Retrieve all settings as a dictionary."""
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT setting_key, setting_value FROM settings")
                rows = cursor.fetchall()
                return {row["setting_key"]: row["setting_value"] for row in rows}

    # ---------------- Dashboard & Analytics Stats ----------------

    def get_dashboard_stats(self) -> Dict[str, Any]:
        """Compute summary statistics for the dashboard cards."""
        today_str = date.today().strftime("%Y-%m-%d")
        now_dt = datetime.now()
        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Total count
                cursor.execute("SELECT COUNT(*) FROM meetings")
                total = cursor.fetchone()[0]

                # Upcoming count (enabled and upcoming status)
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE is_enabled = 1 AND status = 'upcoming'")
                upcoming = cursor.fetchone()[0]

                # Completed count
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE status = 'completed'")
                completed = cursor.fetchone()[0]

                # Missed count
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE status = 'missed'")
                missed = cursor.fetchone()[0]

                # Attended count
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE attended_status = 'attended'")
                attended = cursor.fetchone()[0]

                # Today count
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE meeting_date = ?", (today_str,))
                today_count = cursor.fetchone()[0]

                # Total hours scheduled
                cursor.execute("SELECT SUM(duration_minutes) FROM meetings")
                sum_mins = cursor.fetchone()[0] or 0
                total_hours = round(sum_mins / 60.0, 1)

                # Next upcoming meeting
                cursor.execute("""
                    SELECT * FROM meetings
                    WHERE is_enabled = 1 AND status = 'upcoming'
                    ORDER BY meeting_date ASC, meeting_time ASC
                """)
                rows = cursor.fetchall()
                next_meeting = None
                for row in rows:
                    m = Meeting.from_row(row)
                    mdt = m.get_datetime()
                    if mdt and mdt >= now_dt:
                        next_meeting = m
                        break

                return {
                    "total": total,
                    "upcoming": upcoming,
                    "completed": completed,
                    "missed": missed,
                    "attended": attended,
                    "today": today_count,
                    "total_hours": total_hours,
                    "next_meeting": next_meeting
                }

    def get_analytics_data(self) -> Dict[str, Any]:
        """Compute comprehensive analytics for the Analytics view."""
        today = date.today()
        now_dt = datetime.now()

        with self._db_lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Totals by status
                cursor.execute("SELECT COUNT(*) FROM meetings")
                total_scheduled = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE LOWER(status) = 'upcoming' AND is_enabled = 1")
                upcoming_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE LOWER(status) = 'completed'")
                completed_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE LOWER(status) = 'missed' OR LOWER(attended_status) = 'missed'")
                missed_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE LOWER(status) = 'cancelled' OR LOWER(attended_status) = 'cancelled'")
                cancelled_count = cursor.fetchone()[0]

                # Attended status
                cursor.execute("SELECT COUNT(*) FROM meetings WHERE LOWER(attended_status) = 'attended'")
                attended_count = cursor.fetchone()[0]

                # Launched from history
                cursor.execute("SELECT COUNT(*) FROM meeting_history WHERE status IN ('opened_auto', 'opened_manual')")
                launched_count = cursor.fetchone()[0]

                # Total scheduled hours
                cursor.execute("SELECT SUM(duration_minutes) FROM meetings")
                total_minutes = cursor.fetchone()[0] or 0
                total_hours = round(total_minutes / 60.0, 1)

                # Platform breakdown
                cursor.execute("SELECT platform, COUNT(*) as cnt FROM meetings GROUP BY platform")
                platform_rows = cursor.fetchall()
                platform_dist = {
                    "google_meet": 0,
                    "zoom": 0,
                    "teams": 0,
                    "custom": 0
                }
                for row in platform_rows:
                    p = (row["platform"] or "google_meet").lower()
                    if p in platform_dist:
                        platform_dist[p] = row["cnt"]
                    else:
                        platform_dist["custom"] += row["cnt"]

                # Weekly statistics (Monday to Sunday of current week)
                start_of_week = today - timedelta(days=today.weekday())
                week_days = []
                for i in range(7):
                    day_d = start_of_week + timedelta(days=i)
                    day_str = day_d.strftime("%Y-%m-%d")
                    cursor.execute("SELECT COUNT(*) FROM meetings WHERE meeting_date = ?", (day_str,))
                    cnt = cursor.fetchone()[0]
                    week_days.append({
                        "day_name": day_d.strftime("%a"),
                        "date_str": day_str,
                        "count": cnt,
                        "is_today": day_d == today
                    })

                # Monthly statistics (this month vs last month)
                this_month_prefix = today.strftime("%Y-%m")
                last_month_date = (today.replace(day=1) - timedelta(days=1))
                last_month_prefix = last_month_date.strftime("%Y-%m")

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE meeting_date LIKE ?", (f"{this_month_prefix}%",))
                this_month_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM meetings WHERE meeting_date LIKE ?", (f"{last_month_prefix}%",))
                last_month_count = cursor.fetchone()[0]

                # Attendance rate: attended / (attended + missed + completed)
                finished = attended_count + missed_count + completed_count
                attendance_rate = round((attended_count / finished * 100), 1) if finished > 0 else 0.0

                return {
                    "total_scheduled": total_scheduled,
                    "upcoming": upcoming_count,
                    "completed": completed_count,
                    "launched": launched_count,
                    "attended": attended_count,
                    "missed": missed_count,
                    "cancelled": cancelled_count,
                    "total_hours": total_hours,
                    "attendance_rate": attendance_rate,
                    "platform_dist": platform_dist,
                    "weekly_stats": week_days,
                    "this_month_count": this_month_count,
                    "last_month_count": last_month_count
                }
