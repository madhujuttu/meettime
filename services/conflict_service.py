"""
Meeting Conflict Detection Service for MeetTime V2.
Detects full overlaps, partial overlaps, and insufficient preparation time
between scheduled meetings.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from database.models import Meeting
from database.database import DatabaseManager


@dataclass
class ConflictDetail:
    conflict_type: str        # 'overlap' or 'insufficient_prep'
    conflicting_meeting: Meeting
    message: str
    overlap_range: str


class ConflictService:
    @staticmethod
    def check_conflicts(
        db: DatabaseManager,
        candidate_date: str,
        candidate_time: str,
        duration_minutes: int = 30,
        prep_time_minutes: int = 0,
        exclude_meeting_id: Optional[int] = None
    ) -> List[ConflictDetail]:
        """
        Check if a candidate meeting conflicts with any existing active upcoming meetings on that date.
        Returns a list of ConflictDetail objects.
        """
        conflicts: List[ConflictDetail] = []

        try:
            candidate_start = datetime.strptime(f"{candidate_date} {candidate_time}", "%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            return conflicts

        cand_has_fixed = bool(duration_minutes and duration_minutes > 0)
        candidate_end = (candidate_start + timedelta(minutes=duration_minutes)) if cand_has_fixed else None
        candidate_prep_start = candidate_start - timedelta(minutes=prep_time_minutes or 0)

        # Retrieve all meetings on that date
        meetings_on_day = db.get_meetings_by_date(candidate_date)

        for m in meetings_on_day:
            # Skip self when editing
            if exclude_meeting_id and m.id == exclude_meeting_id:
                continue

            # Only check active, upcoming meetings
            if not m.is_enabled or m.status != "upcoming":
                continue

            m_start = m.get_datetime()
            if not m_start:
                continue

            m_has_fixed = m.has_fixed_duration()
            m_end = (m_start + timedelta(minutes=m.duration_minutes)) if m_has_fixed else None
            m_prep_start = m_start - timedelta(minutes=m.prep_time_minutes or 0)
            time_fmt = "%I:%M %p"

            # 1. Direct Time Overlap Check
            has_overlap = False
            overlap_desc = ""

            if candidate_start == m_start:
                has_overlap = True
                overlap_desc = f"Both start at {m_start.strftime(time_fmt)}"
            elif cand_has_fixed and m_has_fixed:
                if candidate_start < m_end and candidate_end > m_start:
                    has_overlap = True
                    overlap_desc = f"{m_start.strftime(time_fmt)} – {m_end.strftime(time_fmt)}"
            elif not cand_has_fixed and m_has_fixed:
                if m_start <= candidate_start < m_end:
                    has_overlap = True
                    overlap_desc = f"{m_start.strftime(time_fmt)} – {m_end.strftime(time_fmt)}"
            elif cand_has_fixed and not m_has_fixed:
                if candidate_start <= m_start < candidate_end:
                    has_overlap = True
                    overlap_desc = f"Starts at {m_start.strftime(time_fmt)} (No fixed end time)"

            if has_overlap:
                msg = f"Overlaps with '{m.meeting_name}' ({overlap_desc})."
                conflicts.append(ConflictDetail(
                    conflict_type="overlap",
                    conflicting_meeting=m,
                    message=msg,
                    overlap_range=overlap_desc
                ))
                continue

            # 2. Preparation Time Conflict Check
            if prep_time_minutes and prep_time_minutes > 0:
                if m_has_fixed and m_end:
                    if candidate_prep_start < m_end and candidate_start >= m_start:
                        msg = (
                            f"Preparation time ({prep_time_minutes}m) overlaps with ending of "
                            f"'{m.meeting_name}' (ends at {m_end.strftime(time_fmt)})."
                        )
                        conflicts.append(ConflictDetail(
                            conflict_type="insufficient_prep",
                            conflicting_meeting=m,
                            message=msg,
                            overlap_range=f"Prep starts {candidate_prep_start.strftime(time_fmt)}, '{m.meeting_name}' ends {m_end.strftime(time_fmt)}"
                        ))
                else:
                    if candidate_prep_start <= m_start <= candidate_start:
                        msg = f"Preparation time ({prep_time_minutes}m) intersects with start of '{m.meeting_name}'."
                        conflicts.append(ConflictDetail(
                            conflict_type="insufficient_prep",
                            conflicting_meeting=m,
                            message=msg,
                            overlap_range=f"Prep starts {candidate_prep_start.strftime(time_fmt)}"
                        ))

            if m.prep_time_minutes and m.prep_time_minutes > 0 and cand_has_fixed and candidate_end:
                if candidate_end > m_prep_start and candidate_start <= m_start:
                    msg = (
                        f"This meeting ends at {candidate_end.strftime(time_fmt)}, overlapping with the "
                        f"preparation time for '{m.meeting_name}' (starts at {m_prep_start.strftime(time_fmt)})."
                    )
                    conflicts.append(ConflictDetail(
                        conflict_type="insufficient_prep",
                        conflicting_meeting=m,
                        message=msg,
                        overlap_range=f"Ends {candidate_end.strftime(time_fmt)}, '{m.meeting_name}' prep starts {m_prep_start.strftime(time_fmt)}"
                    ))

        return conflicts
