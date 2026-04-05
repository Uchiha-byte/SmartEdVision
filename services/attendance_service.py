"""
Attendance service for SmartEdVision.

Provides functions to mark attendance, retrieve student statistics,
and fetch class attendance lists.

Requirements: 3.4, 3.8, 3.9, 4.6, 8.1, 8.2, 9.2, 9.3
"""
import logging
from datetime import datetime
from typing import Optional

from utils.supabase_client import get_client

logger = logging.getLogger(__name__)

# Valid attendance methods
VALID_METHODS = {"face", "qr", "manual"}


def mark_attendance(
    student_id: str,
    subject_id: int,
    timetable_id: int,
    method: str,
    confidence_score: Optional[float] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
) -> dict:
    """Insert an attendance record for a student.

    Uses today's date and sets status to 'Present'. Catches UNIQUE
    constraint violations (student + subject + timetable + date) and
    returns an ``already_marked`` error instead of raising.

    Args:
        student_id: UUID of the student (from profiles.id).
        subject_id: ID of the subject.
        timetable_id: ID of the timetable slot.
        method: One of 'face', 'qr', or 'manual'.
        confidence_score: Optional face recognition confidence (0–100).
        lat: Optional GPS latitude at time of marking.
        lng: Optional GPS longitude at time of marking.

    Returns:
        {"success": True, "record": dict} on success, or
        {"success": False, "error": str, "message": str} on failure.

    Requirements: 3.4, 3.8, 4.6
    """
    try:
        if method not in VALID_METHODS:
            return {
                "success": False,
                "error": "invalid_method",
                "message": f"Method must be one of: {', '.join(sorted(VALID_METHODS))}.",
            }

        today = datetime.now().date().isoformat()

        record_data: dict = {
            "student_id": student_id,
            "subject_id": subject_id,
            "timetable_id": timetable_id,
            "date": today,
            "status": "Present",
            "method": method,
        }

        if confidence_score is not None:
            record_data["confidence_score"] = confidence_score
        if lat is not None:
            record_data["latitude"] = lat
        if lng is not None:
            record_data["longitude"] = lng

        supabase = get_client()
        response = supabase.table("attendance").insert(record_data).execute()

        inserted = response.data[0] if response.data else record_data

        return {"success": True, "record": inserted}

    except Exception as exc:
        error_str = str(exc)
        # Detect PostgreSQL UNIQUE constraint violation (error code 23505)
        if "23505" in error_str or "duplicate key" in error_str.lower():
            return {
                "success": False,
                "error": "already_marked",
                "message": "Attendance already recorded for this class.",
            }

        logger.exception("Unexpected error in mark_attendance()")
        return {
            "success": False,
            "error": "internal_error",
            "message": "Something went wrong. Please try again.",
        }


def get_student_stats(student_id: str) -> dict:
    """Compute overall and per-subject attendance statistics for a student.

    Queries all attendance records for the student, then aggregates:
    - Overall: total classes, present count, percentage.
    - Per-subject: same breakdown with subject name.

    Args:
        student_id: UUID of the student.

    Returns:
        {
            "total": int,
            "present": int,
            "percentage": float,
            "by_subject": list[dict]  # each has subject_id, subject_name,
                                      # total, present, percentage
        }
        or {"success": False, "error": str, "message": str} on failure.

    Requirements: 8.1, 8.2
    """
    try:
        supabase = get_client()

        # Fetch all attendance records for the student, joining subjects
        response = (
            supabase.table("attendance")
            .select("status, subject_id, subjects(id, name)")
            .eq("student_id", student_id)
            .execute()
        )

        records = response.data or []

        total = len(records)
        present = sum(1 for r in records if r.get("status") == "Present")
        percentage = round((present / total * 100), 2) if total > 0 else 0.0

        # Build per-subject breakdown
        subject_map: dict[int, dict] = {}
        for r in records:
            sid = r.get("subject_id")
            subject_info = r.get("subjects") or {}
            subject_name = subject_info.get("name", "Unknown") if isinstance(subject_info, dict) else "Unknown"

            if sid not in subject_map:
                subject_map[sid] = {
                    "subject_id": sid,
                    "subject_name": subject_name,
                    "total": 0,
                    "present": 0,
                }

            subject_map[sid]["total"] += 1
            if r.get("status") == "Present":
                subject_map[sid]["present"] += 1

        by_subject = []
        for entry in subject_map.values():
            sub_total = entry["total"]
            sub_present = entry["present"]
            entry["percentage"] = round((sub_present / sub_total * 100), 2) if sub_total > 0 else 0.0
            by_subject.append(entry)

        # Requirement 13.1: notify student when attendance drops below 75%
        if percentage < 75.0:
            try:
                supabase.table("notifications").insert({
                    "user_id": student_id,
                    "title": "Low Attendance Warning",
                    "message": (
                        f"Your overall attendance is {percentage:.1f}%, "
                        "which is below the required 75%."
                    ),
                    "type": "attendance_warning",
                    "is_read": False,
                }).execute()
            except Exception as notif_exc:
                logger.warning(
                    "Failed to insert low-attendance notification for student %s: %s",
                    student_id,
                    notif_exc,
                )

        return {
            "total": total,
            "present": present,
            "percentage": percentage,
            "by_subject": by_subject,
        }

    except Exception as exc:
        logger.exception("Unexpected error in get_student_stats()")
        return {
            "success": False,
            "error": "internal_error",
            "message": "Something went wrong. Please try again.",
        }


def get_class_attendance(subject_id: int, date: str) -> list:
    """Return the attendance list for a subject on a given date.

    Joins attendance with profiles to include student names.

    Args:
        subject_id: ID of the subject.
        date: ISO date string (YYYY-MM-DD).

    Returns:
        List of dicts, each containing:
            student_id, student_name, status, method,
            confidence_score, marked_at.
        Returns an empty list if no records are found.
        Returns [{"error": str, "message": str}] on failure.

    Requirements: 9.2, 9.3
    """
    try:
        supabase = get_client()

        response = (
            supabase.table("attendance")
            .select("student_id, status, method, confidence_score, marked_at, profiles(full_name)")
            .eq("subject_id", subject_id)
            .eq("date", date)
            .execute()
        )

        records = response.data or []

        result = []
        for r in records:
            profile_info = r.get("profiles") or {}
            student_name = profile_info.get("full_name", "Unknown") if isinstance(profile_info, dict) else "Unknown"

            result.append({
                "student_id": r.get("student_id"),
                "student_name": student_name,
                "status": r.get("status"),
                "method": r.get("method"),
                "confidence_score": r.get("confidence_score"),
                "marked_at": r.get("marked_at"),
            })

        return result

    except Exception as exc:
        logger.exception("Unexpected error in get_class_attendance()")
        return [{"error": "internal_error", "message": "Something went wrong. Please try again."}]
