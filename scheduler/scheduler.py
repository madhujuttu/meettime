"""
Scheduler engine for MeetTime V2 using APScheduler.
Handles accurate job scheduling, recurring calculations, recovery on restart,
duplicate execution prevention, advance notifications, and preparation workspace triggers.
"""
import logging
import threading
from datetime import datetime, date, time, timedelta
from typing import Optional, Callable, Dict, Set
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger

from database.database import DatabaseManager
from database.models import Meeting, MeetingHistory

logger = logging.getLogger("MeetTime.Scheduler")

DAY_MAP = {
    "Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6,
    "Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3,
    "Friday": 4, "Saturday": 5, "Sunday": 6
}


def calculate_next_occurrence(meeting: Meeting, after_dt: Optional[datetime] = None) -> Optional[datetime]:
    """
    Calculate the next occurrence datetime for a meeting strictly after `after_dt`.
    Returns None if the meeting does not recur.
    """
    if not after_dt:
        after_dt = datetime.now()

    r_type = (meeting.recurrence_type or "none").lower()
    if r_type == "none":
        return None

    try:
        hour, minute = map(int, meeting.meeting_time.split(":"))
    except Exception:
        hour, minute = 9, 0

    target_time = time(hour, minute)

    if r_type == "daily":
        candidate_today = datetime.combine(after_dt.date(), target_time)
        if candidate_today > after_dt:
            return candidate_today
        return datetime.combine(after_dt.date() + timedelta(days=1), target_time)

    elif r_type == "weekly":
        orig_dt = meeting.get_datetime()
        if not orig_dt:
            orig_dt = datetime.combine(after_dt.date(), target_time)

        target_weekday = orig_dt.weekday()
        days_ahead = (target_weekday - after_dt.weekday()) % 7
        candidate = datetime.combine(after_dt.date() + timedelta(days=days_ahead), target_time)
        if candidate <= after_dt:
            candidate += timedelta(days=7)
        return candidate

    elif r_type == "weekdays":
        for offset in range(0, 8):
            d = after_dt.date() + timedelta(days=offset)
            if d.weekday() < 5:  # Mon-Fri
                candidate = datetime.combine(d, target_time)
                if candidate > after_dt:
                    return candidate
        return None

    elif r_type == "custom":
        if not meeting.recurrence_days:
            return None
        valid_weekdays = set()
        for part in meeting.recurrence_days.split(","):
            part_clean = part.strip()
            if part_clean in DAY_MAP:
                valid_weekdays.add(DAY_MAP[part_clean])

        if not valid_weekdays:
            return None

        for offset in range(0, 15):
            d = after_dt.date() + timedelta(days=offset)
            if d.weekday() in valid_weekdays:
                candidate = datetime.combine(d, target_time)
                if candidate > after_dt:
                    return candidate
        return None

    return None


class MeetingScheduler:
    def __init__(
        self,
        db: DatabaseManager,
        on_meeting_trigger: Optional[Callable[[Meeting], None]] = None,
        on_prep_trigger: Optional[Callable[[Meeting], None]] = None,
        on_early_reminder_trigger: Optional[Callable[[Meeting, int], None]] = None
    ):
        self.db = db
        self.on_meeting_trigger = on_meeting_trigger
        self.on_prep_trigger = on_prep_trigger
        self.on_early_reminder_trigger = on_early_reminder_trigger
        self.on_scheduler_updated: Optional[Callable[[], None]] = None

        self._scheduler = BackgroundScheduler(daemon=True)
        self._firing_meetings: Set[int] = set()
        self._firing_preps: Set[int] = set()
        self._lock = threading.Lock()
        self._is_running = False

    def start(self):
        """Start the background scheduler and recover pending schedules."""
        with self._lock:
            if not self._is_running:
                self._scheduler.start()
                self._is_running = True
                logger.info("MeetingScheduler started.")
                self.recover_and_sync_all()

    def shutdown(self):
        """Stop the background scheduler cleanly."""
        with self._lock:
            if self._is_running:
                try:
                    self._scheduler.shutdown(wait=False)
                except Exception as e:
                    logger.warning(f"Error during scheduler shutdown: {e}")
                self._is_running = False
                logger.info("MeetingScheduler stopped.")

    def stop(self):
        """Alias for shutdown()."""
        self.shutdown()

    def is_running(self) -> bool:
        return self._is_running and self._scheduler.running

    def _job_id(self, meeting_id: int) -> str:
        return f"meeting_{meeting_id}"

    def _prep_job_id(self, meeting_id: int) -> str:
        return f"prep_{meeting_id}"

    def _early_job_id(self, meeting_id: int) -> str:
        return f"early_{meeting_id}"

    def schedule_meeting(self, meeting: Meeting):
        """Schedule meeting start trigger, preparation trigger, and early reminder."""
        if not meeting.id or not meeting.is_enabled or meeting.status != "upcoming":
            self.cancel_meeting(meeting.id)
            return

        dt = meeting.get_datetime()
        if not dt:
            logger.warning(f"Cannot schedule meeting {meeting.id}: invalid datetime.")
            return

        now = datetime.now()
        job_id = self._job_id(meeting.id)

        # Clean existing auxiliary jobs before rescheduling
        self._remove_job_safe(self._prep_job_id(meeting.id))
        self._remove_job_safe(self._early_job_id(meeting.id))

        # Past meeting recovery
        if dt < now:
            if (now - dt).total_seconds() <= 300:
                logger.info(f"Meeting {meeting.id} within 5m grace period. Triggering now.")
                self._scheduler.add_job(
                    func=self._execute_meeting_trigger,
                    trigger=DateTrigger(run_date=now + timedelta(seconds=1)),
                    args=[meeting.id],
                    id=job_id,
                    replace_existing=True,
                    misfire_grace_time=60
                )
            else:
                self._handle_past_meeting(meeting)
            return

        # 1. Main Meeting Start Job
        try:
            self._scheduler.add_job(
                func=self._execute_meeting_trigger,
                trigger=DateTrigger(run_date=dt),
                args=[meeting.id],
                id=job_id,
                replace_existing=True,
                misfire_grace_time=300
            )
            logger.info(f"Scheduled meeting {meeting.id} ({meeting.meeting_name}) for {dt}")
        except Exception as e:
            logger.error(f"Failed to schedule job for meeting {meeting.id}: {e}")

        # 2. Preparation Workspace Trigger Job (if prep_time_minutes > 0)
        if meeting.prep_time_minutes and meeting.prep_time_minutes > 0:
            prep_dt = dt - timedelta(minutes=meeting.prep_time_minutes)
            if prep_dt > now:
                prep_id = self._prep_job_id(meeting.id)
                try:
                    self._scheduler.add_job(
                        func=self._execute_prep_trigger,
                        trigger=DateTrigger(run_date=prep_dt),
                        args=[meeting.id],
                        id=prep_id,
                        replace_existing=True,
                        misfire_grace_time=120
                    )
                    logger.info(f"Scheduled preparation mode for meeting {meeting.id} at {prep_dt}")
                except Exception as e:
                    logger.error(f"Failed to schedule prep job for meeting {meeting.id}: {e}")

        # 3. Early Reminder Trigger Job (if custom_reminder_minutes > 0)
        if meeting.custom_reminder_minutes and meeting.custom_reminder_minutes > 0:
            early_dt = dt - timedelta(minutes=meeting.custom_reminder_minutes)
            if early_dt > now:
                early_id = self._early_job_id(meeting.id)
                try:
                    self._scheduler.add_job(
                        func=self._execute_early_reminder_trigger,
                        trigger=DateTrigger(run_date=early_dt),
                        args=[meeting.id, meeting.custom_reminder_minutes],
                        id=early_id,
                        replace_existing=True,
                        misfire_grace_time=120
                    )
                    logger.info(f"Scheduled early reminder for meeting {meeting.id} at {early_dt}")
                except Exception as e:
                    logger.error(f"Failed to schedule early reminder for meeting {meeting.id}: {e}")

    def cancel_meeting(self, meeting_id: Optional[int]):
        """Remove scheduled jobs for a meeting."""
        if not meeting_id:
            return
        self._remove_job_safe(self._job_id(meeting_id))
        self._remove_job_safe(self._prep_job_id(meeting_id))
        self._remove_job_safe(self._early_job_id(meeting_id))

    def _remove_job_safe(self, job_id: str):
        if self._scheduler.get_job(job_id):
            try:
                self._scheduler.remove_job(job_id)
            except Exception as e:
                logger.debug(f"Could not remove job {job_id}: {e}")

    def recover_and_sync_all(self):
        """Recover and schedule all upcoming enabled meetings from database."""
        upcoming_meetings = self.db.get_upcoming_meetings()
        logger.info(f"Recovering {len(upcoming_meetings)} upcoming meetings...")
        for m in upcoming_meetings:
            self.schedule_meeting(m)

        if self.on_scheduler_updated:
            self.on_scheduler_updated()

    def _handle_past_meeting(self, meeting: Meeting):
        """Handle a meeting whose scheduled time passed while the app was closed."""
        now = datetime.now()
        r_type = (meeting.recurrence_type or "none").lower()

        if r_type != "none":
            next_dt = calculate_next_occurrence(meeting, after_dt=now)
            if next_dt:
                meeting.meeting_date = next_dt.strftime("%Y-%m-%d")
                meeting.meeting_time = next_dt.strftime("%H:%M")
                meeting.status = "upcoming"
                self.db.update_meeting(meeting)
                logger.info(f"Advanced recurring meeting {meeting.id} to next occurrence: {next_dt}")
                self.schedule_meeting(meeting)
            else:
                meeting.status = "missed"
                self.db.update_meeting(meeting)
        else:
            meeting.status = "missed"
            self.db.update_meeting(meeting)
            self.db.add_history(MeetingHistory(
                meeting_id=meeting.id,
                meeting_name=meeting.meeting_name,
                meet_url=meeting.meet_url,
                scheduled_time=f"{meeting.meeting_date} {meeting.meeting_time}",
                launch_time=now.isoformat(),
                status="missed",
                notes="Missed while application was not running."
            ))
            logger.info(f"Marked past meeting {meeting.id} ({meeting.meeting_name}) as missed.")

    def _execute_prep_trigger(self, meeting_id: int):
        """Executed when preparation lead time arrives."""
        with self._lock:
            if meeting_id in self._firing_preps:
                return
            self._firing_preps.add(meeting_id)

        try:
            meeting = self.db.get_meeting(meeting_id)
            if not meeting or not meeting.is_enabled or meeting.status != "upcoming":
                return

            logger.info(f"===> PREPARATION MODE TRIGGERED for meeting {meeting.id}: {meeting.meeting_name} <===")
            if self.on_prep_trigger:
                try:
                    self.on_prep_trigger(meeting)
                except Exception as e:
                    logger.error(f"Error in on_prep_trigger callback: {e}", exc_info=True)
        finally:
            with self._lock:
                self._firing_preps.discard(meeting_id)

    def _execute_early_reminder_trigger(self, meeting_id: int, minutes_before: int):
        """Executed when an early reminder interval arrives."""
        meeting = self.db.get_meeting(meeting_id)
        if not meeting or not meeting.is_enabled or meeting.status != "upcoming":
            return

        logger.info(f"Early reminder for meeting {meeting.id}: {minutes_before} minutes ahead.")
        if self.on_early_reminder_trigger:
            try:
                self.on_early_reminder_trigger(meeting, minutes_before)
            except Exception as e:
                logger.error(f"Error in on_early_reminder_trigger callback: {e}")

    def _execute_meeting_trigger(self, meeting_id: int):
        """
        Executed when scheduled meeting time arrives.
        Guarantees thread-safe atomic execution with duplicate prevention.
        """
        with self._lock:
            if meeting_id in self._firing_meetings:
                logger.warning(f"Meeting {meeting_id} already firing. Duplicate prevented.")
                return
            self._firing_meetings.add(meeting_id)

        try:
            meeting = self.db.get_meeting(meeting_id)
            if not meeting:
                logger.warning(f"Meeting {meeting_id} not found in database during trigger.")
                return

            if not meeting.is_enabled or meeting.status != "upcoming":
                logger.info(f"Meeting {meeting_id} is disabled or not upcoming (status={meeting.status}).")
                return

            logger.info(f"===> TRIGGERING MEETING: {meeting.meeting_name} (ID: {meeting.id}) <===")

            # Recurrence transition
            r_type = (meeting.recurrence_type or "none").lower()
            if r_type != "none":
                next_dt = calculate_next_occurrence(meeting, after_dt=datetime.now())
                if next_dt:
                    meeting.meeting_date = next_dt.strftime("%Y-%m-%d")
                    meeting.meeting_time = next_dt.strftime("%H:%M")
                    self.db.update_meeting(meeting)
                    self.schedule_meeting(meeting)
                    logger.info(f"Recurring meeting {meeting.id} scheduled for next run: {next_dt}")
            else:
                meeting.status = "completed"
                self.db.update_meeting(meeting)

            if self.on_meeting_trigger:
                try:
                    self.on_meeting_trigger(meeting)
                except Exception as e:
                    logger.error(f"Error in on_meeting_trigger callback: {e}", exc_info=True)

            if self.on_scheduler_updated:
                try:
                    self.on_scheduler_updated()
                except Exception as e:
                    logger.debug(f"Error in on_scheduler_updated callback: {e}")

        finally:
            with self._lock:
                self._firing_meetings.discard(meeting_id)
