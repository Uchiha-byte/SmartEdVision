"""
Unit tests for services/timetable_service.py

Tests cover:
- detect_free_slots() pure function logic
- get_free_periods() date-to-day conversion and delegation
- get_student_schedule() error handling

Requirements: 6.1, 8.3, 12.2, 12.3, 12.4
"""
import sys
import types
import pytest
from unittest.mock import patch, MagicMock

# ---------------------------------------------------------------------------
# Stub out the supabase package before importing the service.
# The local `supabase/` migrations folder shadows the installed package,
# so we inject a minimal fake module to allow imports to succeed.
# ---------------------------------------------------------------------------
_fake_supabase = types.ModuleType("supabase")
_fake_supabase.create_client = MagicMock()
_fake_supabase.Client = object
sys.modules.setdefault("supabase", _fake_supabase)

_fake_dotenv = types.ModuleType("dotenv")
_fake_dotenv.load_dotenv = lambda: None
sys.modules.setdefault("dotenv", _fake_dotenv)

from services.timetable_service import detect_free_slots, get_free_periods, get_student_schedule  # noqa: E402


# ---------------------------------------------------------------------------
# detect_free_slots — pure function tests
# ---------------------------------------------------------------------------

class TestDetectFreeSlots:
    def test_all_slots_free_when_no_schedule(self):
        """With no scheduled entries, all 8 slots should be free."""
        result = detect_free_slots([])
        assert len(result) == 8
        assert result[0] == {"start": "09:00", "end": "10:00", "duration_minutes": 60}
        assert result[-1] == {"start": "16:00", "end": "17:00", "duration_minutes": 60}

    def test_no_free_slots_when_fully_scheduled(self):
        """When every hour is covered, no free slots should be returned."""
        scheduled = [
            {"start_time": f"{h:02d}:00", "end_time": f"{h+1:02d}:00"}
            for h in range(9, 17)
        ]
        result = detect_free_slots(scheduled)
        assert result == []

    def test_single_class_removes_one_slot(self):
        """A single 1-hour class should remove exactly that slot."""
        scheduled = [{"start_time": "10:00", "end_time": "11:00"}]
        result = detect_free_slots(scheduled)
        assert len(result) == 7
        starts = [s["start"] for s in result]
        assert "10:00" not in starts

    def test_two_hour_class_removes_two_slots(self):
        """A 2-hour class (10:00–12:00) should remove both 10:00 and 11:00 slots."""
        scheduled = [{"start_time": "10:00", "end_time": "12:00"}]
        result = detect_free_slots(scheduled)
        assert len(result) == 6
        starts = [s["start"] for s in result]
        assert "10:00" not in starts
        assert "11:00" not in starts

    def test_free_slot_structure(self):
        """Each free slot dict must have start, end, and duration_minutes=60."""
        result = detect_free_slots([])
        for slot in result:
            assert "start" in slot
            assert "end" in slot
            assert slot["duration_minutes"] == 60

    def test_slots_are_contiguous_hours(self):
        """Consecutive slots should form a contiguous sequence."""
        result = detect_free_slots([])
        for i in range(len(result) - 1):
            assert result[i]["end"] == result[i + 1]["start"]

    def test_partial_overlap_does_not_block_slot(self):
        """An entry that only partially covers a slot should NOT block it.

        E.g. a class 09:30–10:30 does not fully cover 09:00–10:00 or 10:00–11:00.
        """
        scheduled = [{"start_time": "09:30", "end_time": "10:30"}]
        result = detect_free_slots(scheduled)
        # Neither 09:00 nor 10:00 slot is fully covered
        starts = [s["start"] for s in result]
        assert "09:00" in starts
        assert "10:00" in starts

    def test_morning_class_leaves_afternoon_free(self):
        """Classes only in the morning should leave afternoon slots free."""
        scheduled = [
            {"start_time": "09:00", "end_time": "10:00"},
            {"start_time": "10:00", "end_time": "11:00"},
        ]
        result = detect_free_slots(scheduled)
        assert len(result) == 6
        starts = [s["start"] for s in result]
        assert "11:00" in starts
        assert "16:00" in starts

    def test_supabase_time_format_with_seconds(self):
        """Supabase may return times as 'HH:MM:SS'; these should be handled."""
        scheduled = [{"start_time": "09:00:00", "end_time": "10:00:00"}]
        result = detect_free_slots(scheduled)
        assert len(result) == 7
        starts = [s["start"] for s in result]
        assert "09:00" not in starts


# ---------------------------------------------------------------------------
# get_free_periods — date-to-day conversion
# ---------------------------------------------------------------------------

class TestGetFreePeriods:
    def test_date_to_day_conversion(self):
        """get_free_periods should extract the correct day name from the date."""
        with patch("services.timetable_service.get_student_schedule") as mock_sched:
            mock_sched.return_value = []
            get_free_periods("student-uuid", "2024-01-15")  # Monday
            mock_sched.assert_called_once_with("student-uuid", "Monday")

    def test_returns_free_slots_from_schedule(self):
        """Should return free slots based on the student's schedule."""
        schedule = [{"start_time": "09:00", "end_time": "10:00"}]
        with patch("services.timetable_service.get_student_schedule", return_value=schedule):
            result = get_free_periods("student-uuid", "2024-01-15")
        assert len(result) == 7
        starts = [s["start"] for s in result]
        assert "09:00" not in starts

    def test_returns_empty_list_on_schedule_error(self):
        """If get_student_schedule returns an error dict, return empty list."""
        error_schedule = [{"error": "internal_error", "message": "Something went wrong."}]
        with patch("services.timetable_service.get_student_schedule", return_value=error_schedule):
            result = get_free_periods("student-uuid", "2024-01-15")
        assert result == []

    def test_returns_empty_list_on_exception(self):
        """If an exception is raised, return empty list gracefully."""
        with patch("services.timetable_service.get_student_schedule", side_effect=RuntimeError("DB down")):
            result = get_free_periods("student-uuid", "2024-01-15")
        assert result == []

    def test_friday_date(self):
        """Verify correct day extraction for a Friday date."""
        with patch("services.timetable_service.get_student_schedule") as mock_sched:
            mock_sched.return_value = []
            get_free_periods("student-uuid", "2024-01-19")  # Friday
            mock_sched.assert_called_once_with("student-uuid", "Friday")


# ---------------------------------------------------------------------------
# get_student_schedule — error handling (DB mocked)
# ---------------------------------------------------------------------------

class TestGetStudentSchedule:
    def _make_supabase_mock(self, profile_data, timetable_data):
        """Helper to build a mock supabase client."""
        mock_client = MagicMock()

        # profiles chain: .table().select().eq().single().execute()
        profile_chain = MagicMock()
        profile_chain.execute.return_value = MagicMock(data=profile_data)
        mock_client.table.return_value.select.return_value.eq.return_value.single.return_value = profile_chain

        # timetable chain: .table().select().eq().eq().order().execute()
        timetable_chain = MagicMock()
        timetable_chain.execute.return_value = MagicMock(data=timetable_data)
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.order.return_value = timetable_chain

        return mock_client

    def test_returns_empty_list_when_no_section(self):
        """If the student has no section, return empty list."""
        with patch("services.timetable_service.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = MagicMock(data={"section": None})
            mock_get.return_value = mock_client
            result = get_student_schedule("student-uuid", "Monday")
        assert result == []

    def test_returns_empty_list_when_profile_missing(self):
        """If profile data is None, return empty list."""
        with patch("services.timetable_service.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = MagicMock(data=None)
            mock_get.return_value = mock_client
            result = get_student_schedule("student-uuid", "Monday")
        assert result == []

    def test_returns_error_dict_on_exception(self):
        """On unexpected exception, return list with error dict."""
        with patch("services.timetable_service.get_client", side_effect=RuntimeError("connection failed")):
            result = get_student_schedule("student-uuid", "Monday")
        assert len(result) == 1
        assert result[0]["error"] == "internal_error"
