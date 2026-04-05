"""
Report service for SmartEdVision.

Generates PDF and Excel attendance reports for a given subject and date range.

Requirements: 11.1, 11.2, 11.3, 11.4
"""
import io
import logging
from typing import List, Dict, Any

from utils.supabase_client import get_client

logger = logging.getLogger(__name__)


def get_report_filename(subject_code: str, from_date: str, to_date: str, ext: str) -> str:
    """Return a standardised report filename.

    Pure function — no I/O.

    Args:
        subject_code: Short subject code (e.g. "CS101").
        from_date: Start date string (e.g. "2024-01-01").
        to_date: End date string (e.g. "2024-01-31").
        ext: File extension without leading dot (e.g. "pdf" or "xlsx").

    Returns:
        Filename string in the format ``attendance_{code}_{from}_{to}.{ext}``.

    Requirements: 11.3
    """
    return f"attendance_{subject_code}_{from_date}_{to_date}.{ext}"


def _fetch_records(subject_id: int, from_date: str, to_date: str) -> tuple[List[Dict[str, Any]], str, str]:
    """Query attendance records joined with profiles and subjects.

    Args:
        subject_id: ID of the subject.
        from_date: Inclusive start date (YYYY-MM-DD).
        to_date: Inclusive end date (YYYY-MM-DD).

    Returns:
        Tuple of (records, subject_name, subject_code).

    Raises:
        ValueError: If no records are found for the given criteria.
        Exception: Re-raises any unexpected DB errors.
    """
    supabase = get_client()

    # Fetch subject info
    subject_resp = (
        supabase.table("subjects")
        .select("name, code")
        .eq("id", subject_id)
        .single()
        .execute()
    )
    subject_data = subject_resp.data or {}
    subject_name = subject_data.get("name", "Unknown Subject")
    subject_code = subject_data.get("code", "UNKNOWN")

    # Fetch attendance records joined with student profiles
    response = (
        supabase.table("attendance")
        .select("student_id, date, status, method, confidence_score, profiles(full_name)")
        .eq("subject_id", subject_id)
        .gte("date", from_date)
        .lte("date", to_date)
        .order("date")
        .execute()
    )

    records = response.data or []

    if not records:
        raise ValueError("No attendance records found for the selected criteria.")

    return records, subject_name, subject_code


def _build_rows(records: List[Dict[str, Any]]) -> tuple[List[tuple], int, int]:
    """Convert raw DB records into display rows and compute summary counts.

    Args:
        records: Raw attendance records from Supabase.

    Returns:
        Tuple of (rows, total_present, total_absent) where each row is
        (student_name, date, status, method, confidence_score_str).
    """
    rows = []
    total_present = 0
    total_absent = 0

    for r in records:
        profile = r.get("profiles") or {}
        student_name = profile.get("full_name", "Unknown") if isinstance(profile, dict) else "Unknown"
        date = r.get("date", "")
        status = r.get("status", "")
        method = r.get("method", "")
        conf = r.get("confidence_score")
        conf_str = f"{conf:.1f}" if conf is not None else "N/A"

        rows.append((student_name, date, status, method, conf_str))

        if status == "Present":
            total_present += 1
        else:
            total_absent += 1

    return rows, total_present, total_absent


def generate_pdf_report(subject_id: int, from_date: str, to_date: str) -> bytes:
    """Generate a PDF attendance report for a subject and date range.

    Queries attendance records joined with profiles and subjects, then
    builds a PDF document with a header, per-student table, and summary row.

    Args:
        subject_id: ID of the subject.
        from_date: Inclusive start date (YYYY-MM-DD).
        to_date: Inclusive end date (YYYY-MM-DD).

    Returns:
        PDF file content as bytes.

    Raises:
        ValueError: If no attendance records exist for the given criteria.

    Requirements: 11.1, 11.4
    """
    try:
        from fpdf import FPDF
        from fpdf.enums import XPos, YPos

        records, subject_name, subject_code = _fetch_records(subject_id, from_date, to_date)
        rows, total_present, total_absent = _build_rows(records)
        total = total_present + total_absent
        attendance_pct = round((total_present / total * 100), 1) if total > 0 else 0.0

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # --- Header ---
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(
            0, 10,
            f"Attendance Report - {subject_name} ({subject_code})",
            new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C",
        )
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(
            0, 8,
            f"Date Range: {from_date} to {to_date}",
            new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C",
        )
        pdf.ln(6)

        # --- Table header ---
        col_widths = [55, 28, 22, 22, 38]
        headers = ["Student Name", "Date", "Status", "Method", "Confidence Score"]

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(220, 220, 220)
        for header, width in zip(headers, col_widths):
            pdf.cell(width, 8, header, border=1, fill=True, align="C")
        pdf.ln()

        # --- Data rows ---
        pdf.set_font("Helvetica", "", 9)
        for student_name, date, status, method, conf_str in rows:
            pdf.cell(col_widths[0], 7, student_name[:30], border=1)
            pdf.cell(col_widths[1], 7, date, border=1, align="C")
            pdf.cell(col_widths[2], 7, status, border=1, align="C")
            pdf.cell(col_widths[3], 7, method, border=1, align="C")
            pdf.cell(col_widths[4], 7, conf_str, border=1, align="C")
            pdf.ln()

        # --- Summary row ---
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(
            0, 8,
            (
                f"Summary -- Total Present: {total_present}  |  "
                f"Total Absent: {total_absent}  |  "
                f"Attendance: {attendance_pct}%"
            ),
            new_x=XPos.LMARGIN, new_y=YPos.NEXT,
        )

        return bytes(pdf.output())

    except ValueError:
        raise
    except Exception:
        logger.exception("Unexpected error in generate_pdf_report()")
        return {
            "success": False,
            "error": "internal_error",
            "message": "Something went wrong. Please try again.",
        }


def generate_excel_report(subject_id: int, from_date: str, to_date: str) -> bytes:
    """Generate an Excel (.xlsx) attendance report for a subject and date range.

    Queries the same data as the PDF report and writes it to an openpyxl
    workbook with bold headers and a summary row at the bottom.

    Args:
        subject_id: ID of the subject.
        from_date: Inclusive start date (YYYY-MM-DD).
        to_date: Inclusive end date (YYYY-MM-DD).

    Returns:
        Excel file content as bytes.

    Raises:
        ValueError: If no attendance records exist for the given criteria.

    Requirements: 11.2, 11.4
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        records, subject_name, subject_code = _fetch_records(subject_id, from_date, to_date)
        rows, total_present, total_absent = _build_rows(records)
        total = total_present + total_absent
        attendance_pct = round((total_present / total * 100), 1) if total > 0 else 0.0

        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance"

        # --- Report title rows ---
        ws.append([f"Attendance Report - {subject_name} ({subject_code})"])
        ws.append([f"Date Range: {from_date} to {to_date}"])
        ws.append([])  # blank spacer

        # --- Bold headers ---
        headers = ["Student Name", "Date", "Status", "Method", "Confidence Score"]
        ws.append(headers)
        header_row_idx = ws.max_row
        bold_font = Font(bold=True)
        header_fill = PatternFill(start_color="DDDDDD", end_color="DDDDDD", fill_type="solid")
        for col_idx, _ in enumerate(headers, start=1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.font = bold_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        # --- Data rows ---
        for student_name, date, status, method, conf_str in rows:
            ws.append([student_name, date, status, method, conf_str])

        # --- Summary row ---
        ws.append([])  # blank spacer
        summary_row = [
            f"Total Present: {total_present}",
            f"Total Absent: {total_absent}",
            f"Attendance: {attendance_pct}%",
            "",
            "",
        ]
        ws.append(summary_row)
        summary_row_idx = ws.max_row
        for col_idx in range(1, 4):
            ws.cell(row=summary_row_idx, column=col_idx).font = bold_font

        # --- Auto-fit column widths (approximate) ---
        col_widths_map = {1: 35, 2: 14, 3: 12, 4: 12, 5: 18}
        for col_idx, width in col_widths_map.items():
            ws.column_dimensions[get_column_letter(col_idx)].width = width

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    except ValueError:
        raise
    except Exception:
        logger.exception("Unexpected error in generate_excel_report()")
        return {
            "success": False,
            "error": "internal_error",
            "message": "Something went wrong. Please try again.",
        }
