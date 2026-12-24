"""
Data models for MeetTime V2 application.
Extends Meeting with multi-platform, duration, preparation, priority, and attendance.
Introduces MeetingNotes, MeetingTask, and MeetingAttachment.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
import os
import sqlite3


@dataclass
class Meeting:
    id: Optional[int] = None
    meeting_name: str = ""
    meet_url: str = ""
    description: str = ""
    meeting_date: str = ""             # Format: YYYY-MM-DD
    meeting_time: str = ""             # Format: HH:MM (24-hour)
    recurrence_type: str = "none"      # "none", "daily", "weekly", "weekdays", "custom"
    recurrence_days: str = ""          # e.g. "Mon,Tue,Wed" for custom
    countdown_seconds: int = 15
    is_enabled: int = 1                # 1 = active, 0 = disabled
    status: str = "upcoming"           # "upcoming", "completed", "missed", "cancelled"
    created_at: str = ""
    updated_at: str = ""
    # V2/V3 Enhancements
    platform: str = "google_meet"                # "google_meet", "zoom", "teams", "custom"
    duration_minutes: Optional[int] = None       # Meeting duration in minutes (None or 0 = No fixed end time)
    prep_time_minutes: int = 0                   # Preparation lead time (0 = disabled, 2, 5, 10, 15, 30)
    priority: str = "normal"                     # "low", "normal", "high", "urgent"
    attended_status: str = "none"                # "none", "attended", "unattended"
    custom_reminder_minutes: int = 0             # Early reminder minutes before meeting (0 = at start)

    def has_fixed_duration(self) -> bool:
        """Check if meeting has an explicit duration or no fixed end time."""
        return bool(self.duration_minutes and self.duration_minutes > 0)

    def duration_display(self) -> str:
        """Return human-readable duration or 'No fixed end time'."""
        if not self.has_fixed_duration():
            return "No fixed end time"
        dur = self.duration_minutes
        if dur < 60:
            return f"{dur}m"
        elif dur % 60 == 0:
            return f"{dur // 60}h"
        else:
            return f"{dur // 60}h {dur % 60}m"

    def get_datetime(self) -> Optional[datetime]:
        """Parse meeting_date and meeting_time into a local datetime object."""
        try:
            return datetime.strptime(f"{self.meeting_date} {self.meeting_time}", "%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            return None

    def get_end_datetime(self) -> Optional[datetime]:
        """Calculate meeting end datetime based on duration, or None if no fixed end time."""
        if not self.has_fixed_duration():
            return None
        dt = self.get_datetime()
        if not dt:
            return None
        return dt + timedelta(minutes=self.duration_minutes)

    def get_prep_datetime(self) -> Optional[datetime]:
        """Calculate preparation mode start datetime."""
        dt = self.get_datetime()
        if not dt or not self.prep_time_minutes or self.prep_time_minutes <= 0:
            return None
        return dt - timedelta(minutes=self.prep_time_minutes)

    def is_past(self) -> bool:
        """Check if meeting scheduled datetime is in the past."""
        dt = self.get_datetime()
        if not dt:
            return False
        return dt < datetime.now()

    def formatted_time(self, time_format: str = "12-hour") -> str:
        """Return formatted time string according to settings."""
        dt = self.get_datetime()
        if not dt:
            return self.meeting_time
        if time_format == "12-hour":
            return dt.strftime("%I:%M %p")
        return dt.strftime("%H:%M")

    def formatted_end_time(self, time_format: str = "12-hour") -> str:
        """Return formatted end time string."""
        end_dt = self.get_end_datetime()
        if not end_dt:
            return ""
        if time_format == "12-hour":
            return end_dt.strftime("%I:%M %p")
        return end_dt.strftime("%H:%M")

    def formatted_date(self) -> str:
        """Return friendly formatted date."""
        dt = self.get_datetime()
        if not dt:
            return self.meeting_date
        today = datetime.now().date()
        meet_date = dt.date()
        if meet_date == today:
            return "Today"
        diff = (meet_date - today).days
        if diff == 1:
            return "Tomorrow"
        if diff == -1:
            return "Yesterday"
        return dt.strftime("%b %d, %Y")

    def recurrence_display_text(self) -> str:
        """Return human-readable recurrence description."""
        r_type = (self.recurrence_type or "none").lower()
        if r_type == "none":
            return "One-time"
        elif r_type == "daily":
            return "Repeats Daily"
        elif r_type == "weekly":
            return "Repeats Weekly"
        elif r_type == "weekdays":
            return "Mon – Fri"
        elif r_type == "custom":
            return f"Days: {self.recurrence_days}" if self.recurrence_days else "Custom Days"
        return r_type.capitalize()

    def platform_display_name(self) -> str:
        """Return human-readable platform name."""
        p = (self.platform or "google_meet").lower()
        if p in ("google_meet", "google meet", "gmeet"):
            return "Google Meet"
        elif p == "zoom":
            return "Zoom"
        elif p in ("teams", "ms_teams", "microsoft teams"):
            return "Microsoft Teams"
        return "Web Meeting"

    def platform_icon(self) -> str:
        """Return icon representing meeting platform."""
        p = (self.platform or "google_meet").lower()
        if p in ("google_meet", "google meet", "gmeet"):
            return "📹"
        elif p == "zoom":
            return "🔵"
        elif p in ("teams", "ms_teams", "microsoft teams"):
            return "👥"
        return "🔗"

    def priority_colors(self) -> Tuple[str, str]:
        """Return (badge_bg, text_color) for priority display."""
        pr = (self.priority or "normal").lower()
        if pr == "urgent":
            return ("#FEE2E2", "#DC2626")  # Red
        elif pr == "high":
            return ("#FEF3C7", "#D97706")  # Orange/Amber
        elif pr == "low":
            return ("#F1F5F9", "#64748B")  # Slate/Gray
        return ("#E0E7FF", "#4F46E5")      # Indigo (normal)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "meeting_name": self.meeting_name,
            "meet_url": self.meet_url,
            "description": self.description,
            "meeting_date": self.meeting_date,
            "meeting_time": self.meeting_time,
            "recurrence_type": self.recurrence_type,
            "recurrence_days": self.recurrence_days,
            "countdown_seconds": self.countdown_seconds,
            "is_enabled": self.is_enabled,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "platform": self.platform,
            "duration_minutes": self.duration_minutes,
            "prep_time_minutes": self.prep_time_minutes,
            "priority": self.priority,
            "attended_status": self.attended_status,
            "custom_reminder_minutes": self.custom_reminder_minutes
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Meeting":
        # Extract keys defensively in case row is from an older schema
        keys = row.keys()
        return cls(
            id=row["id"],
            meeting_name=row["meeting_name"],
            meet_url=row["meet_url"],
            description=row["description"] or "",
            meeting_date=row["meeting_date"],
            meeting_time=row["meeting_time"],
            recurrence_type=row["recurrence_type"] or "none",
            recurrence_days=row["recurrence_days"] or "",
            countdown_seconds=row["countdown_seconds"] if row["countdown_seconds"] is not None else 15,
            is_enabled=row["is_enabled"] if row["is_enabled"] is not None else 1,
            status=row["status"] or "upcoming",
            created_at=row["created_at"] or "",
            updated_at=row["updated_at"] or "",
            platform=row["platform"] if "platform" in keys and row["platform"] else "google_meet",
            duration_minutes=(row["duration_minutes"] if "duration_minutes" in keys and row["duration_minutes"] and row["duration_minutes"] > 0 else None),
            prep_time_minutes=row["prep_time_minutes"] if "prep_time_minutes" in keys and row["prep_time_minutes"] is not None else 0,
            priority=row["priority"] if "priority" in keys and row["priority"] else "normal",
            attended_status=row["attended_status"] if "attended_status" in keys and row["attended_status"] else "none",
            custom_reminder_minutes=row["custom_reminder_minutes"] if "custom_reminder_minutes" in keys and row["custom_reminder_minutes"] is not None else 0
        )


@dataclass
class MeetingNotes:
    id: Optional[int] = None
    meeting_id: int = 0
    agenda: str = ""
    personal_notes: str = ""
    discussion_points: str = ""
    updated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "meeting_id": self.meeting_id,
            "agenda": self.agenda,
            "personal_notes": self.personal_notes,
            "discussion_points": self.discussion_points,
            "updated_at": self.updated_at
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "MeetingNotes":
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            agenda=row["agenda"] or "",
            personal_notes=row["personal_notes"] or "",
            discussion_points=row["discussion_points"] or "",
            updated_at=row["updated_at"] or ""
        )


@dataclass
class MeetingTask:
    id: Optional[int] = None
    meeting_id: int = 0
    task_title: str = ""
    is_completed: int = 0
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "meeting_id": self.meeting_id,
            "task_title": self.task_title,
            "is_completed": self.is_completed,
            "created_at": self.created_at
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "MeetingTask":
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            task_title=row["task_title"],
            is_completed=row["is_completed"] or 0,
            created_at=row["created_at"] or ""
        )


@dataclass
class MeetingAttachment:
    id: Optional[int] = None
    meeting_id: int = 0
    file_name: str = ""
    file_path: str = ""
    file_type: str = ""
    file_size: int = 0
    created_at: str = ""

    def file_exists(self) -> bool:
        """Check if local file is still present on disk."""
        return os.path.exists(self.file_path) if self.file_path else False

    def exists_on_disk(self) -> bool:
        """Alias for file_exists."""
        return self.file_exists()

    def formatted_size(self) -> str:
        """Return human-readable file size."""
        if not self.file_size or self.file_size < 1024:
            return f"{self.file_size or 0} B"
        elif self.file_size < 1024 * 1024:
            return f"{self.file_size / 1024:.1f} KB"
        else:
            return f"{self.file_size / (1024 * 1024):.1f} MB"

    def get_icon(self) -> str:
        """Return icon representing file extension."""
        ext = os.path.splitext(self.file_name)[1].lower()
        if ext == ".pdf":
            return "📕"
        elif ext in (".docx", ".doc"):
            return "📘"
        elif ext in (".xlsx", ".xls", ".csv"):
            return "📗"
        elif ext in (".pptx", ".ppt"):
            return "📙"
        elif ext in (".png", ".jpg", ".jpeg"):
            return "🖼️"
        elif ext == ".txt":
            return "📝"
        return "📎"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "meeting_id": self.meeting_id,
            "file_name": self.file_name,
            "file_path": self.file_path,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "created_at": self.created_at
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "MeetingAttachment":
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            file_name=row["file_name"],
            file_path=row["file_path"],
            file_type=row["file_type"] or "",
            file_size=row["file_size"] or 0,
            created_at=row["created_at"] or ""
        )


@dataclass
class MeetingHistory:
    id: Optional[int] = None
    meeting_id: Optional[int] = None
    meeting_name: str = ""
    meet_url: str = ""
    scheduled_time: str = ""
    launch_time: str = ""
    status: str = "opened_auto"  # 'opened_auto', 'opened_manual', 'cancelled', 'missed', 'snoozed', 'attended'
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "meeting_id": self.meeting_id,
            "meeting_name": self.meeting_name,
            "meet_url": self.meet_url,
            "scheduled_time": self.scheduled_time,
            "launch_time": self.launch_time,
            "status": self.status,
            "notes": self.notes
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "MeetingHistory":
        return cls(
            id=row["id"],
            meeting_id=row["meeting_id"],
            meeting_name=row["meeting_name"] or "",
            meet_url=row["meet_url"] or "",
            scheduled_time=row["scheduled_time"] or "",
            launch_time=row["launch_time"] or "",
            status=row["status"] or "",
            notes=row["notes"] or ""
        )
