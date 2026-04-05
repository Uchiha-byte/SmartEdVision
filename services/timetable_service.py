"""
Timetable service for SmartEdVision.

Provides functions to retrieve a student's daily schedule and detect
free periods within institution hours (09:00–17:00).

Requirements: 6.1, 8.3, 12.2, 12.3, 12.4
"""
import logging
from datetime import datetime, time

from utils.supabase_client import get_client

logger = logging.getLogger(__name__)

# Institution operating hours
DAY_START_DEFAULT = "09:00"
DAY_END_DEFAULT = "17:00"


def _parse_time(t: str) -> time:
    """Parse 'HH:MM' string into a datetime.time object."""
    return datetime.strptime(t, "%H:%M").time()


def detect_free_slots(
    scheduled: list[dict],
    day_start: str = DAY_START_DEFAULT,
    day_end: str = DAY_END_DEFAULT,
) -> list[dict]:
    """Detect free one-hour slots within institution hours.

    Pure function: iterates fixed 1-hour slots from day_start to day_end
    and marks a slot as free if no timetable entry covers it entirely.

    A slot [slot_start, slot_end) is considered scheduled if any entry
    satisfies: entry.start_time <= slot_start AND entry.end_time >= slot_end.

    Args:
        scheduled: List of timetable entry dicts, each containing
            'start_time' and 'end_time' as 'HH:MM' strings or TIME values.
        day_start: Institution start time, default '09:00'.
        day_end: Institution end time, default '17:00'.

    Returns:
        List of free slot dicts:
        [{"start": "HH:MM", "end": "HH:MM", "duration_minutes": 60}, ...]

    Requirements: 6.1, 12.4
    """
    start_hour = _parse_time(day_start)
    end_hour = _parse_time(day_end)

    # Normalise scheduled entries: extract HH:MM from whatever format is stored
    def _to_time(val) -> time:
        if isinstance(val, time):
            return val
        # Supabase may return 'HH:MM:SS' or 'HH:MM'
        s = str(val)[:5]
        return _parse_time(s)

    parsed_entries = [
        (_to_time(e["start_time"]), _to_time(e["end_time"]))
        for e in scheduled
        if "start_time" in e and "end_time" in e
    ]

    free_slots: list[dict] = []

    # Walk through each 1-hour slot
    current = start_hour
    while current < end_hour:
        # Compute slot end (1 hour later)
        slot_end_dt = datetime.combine(datetime.today(), current).replace(
            hour=current.hour + 1
        )
        slot_end = slot_end_dt.time()

        if slot_end > end_hour:
            break

        is_scheduled = any(
            entry_start <= current and entry_end >= slot_end
            for entry_start, entry_end in parsed_entries
        )

        if not is_scheduled:
            free_slots.append(
                {
                    "start": current.strftime("%H:%M"),
                    "end": slot_end.strftime("%H:%M"),
                    "duration_minutes": 60,
                }
            )

        current = slot_end

    return free_slots


def get_student_schedule(student_id: str, day: str) -> list[dict]:
    """Return a student's timetable entries for a given day.

    Fetches the student's section from the profiles table, then queries
    the timetable joined with subjects for that section and day, ordered
    by start_time.

    Args:
        student_id: UUID of the student.
        day: Day name, e.g. 'Monday', 'Tuesday', etc.

    Returns:
        List of timetable entry dicts, each containing:
            id, subject_id, section, day, start_time, end_time,
            room_number, and a nested 'subjects' dict with
            id, name, code, department, semester, teacher_id.
        Returns an empty list if no entries are found.
        Returns [{"error": str, "message": str}] on failure.

    Requirements: 12.2, 12.3
    """
    try:
        supabase = get_client()

        # Step 1: fetch the student's section from profiles
        profile_resp = (
            supabase.table("profiles")
            .select("section")
            .eq("id", student_id)
            .single()
            .execute()
        )

        profile = profile_resp.data
        if not profile or not profile.get("section"):
            logger.warning("No section found for student %s", student_id)
            return []

        section = profile["section"]

        # Step 2: query timetable joined with subjects for section + day
        timetable_resp = (
            supabase.table("timetable")
            .select("id, subject_id, section, day, start_time, end_time, room_number, subjects(id, name, code, department, semester, teacher_id)")
            .eq("section", section)
            .eq("day", day)
            .order("start_time")
            .execute()
        )

        return timetable_resp.data or []

    except Exception:
        logger.exception("Unexpected error in get_student_schedule()")
        return [{"error": "internal_error", "message": "Something went wrong. Please try again."}]


def get_free_periods(student_id: str, date: str) -> list[dict]:
    """Return free one-hour periods for a student on a given date.

    Derives the day name from the ISO date string, fetches the student's
    schedule via get_student_schedule(), then computes free slots via
    detect_free_slots().

    Args:
        student_id: UUID of the student.
        date: ISO date string (YYYY-MM-DD).

    Returns:
        List of free period dicts:
        [{"start": "HH:MM", "end": "HH:MM", "duration_minutes": 60}, ...]
        Returns an empty list if no free periods exist or on error.

    Requirements: 6.1, 12.4
    """
    try:
        # Extract day name from ISO date
        day_name = datetime.strptime(date, "%Y-%m-%d").strftime("%A")

        schedule = get_student_schedule(student_id, day_name)

        # If schedule returned an error dict, treat as empty
        if schedule and isinstance(schedule[0], dict) and "error" in schedule[0]:
            logger.warning(
                "get_student_schedule returned error for student %s on %s",
                student_id,
                date,
            )
            return []

        return detect_free_slots(schedule)

    except Exception:
        logger.exception("Unexpected error in get_free_periods()")
        return []
