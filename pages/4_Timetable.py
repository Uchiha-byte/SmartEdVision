"""
Timetable page for SmartEdVision.

Role-aware rendering:
  - student: day selector, daily schedule table with free period markers
  - teacher: day selector, their assigned subjects' timetable
  - admin: form to create new timetable entries

Requirements: 8.3, 9.1, 10.6, 12.1, 12.2, 12.3
"""
import datetime

import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client
from services import timetable_service

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("student")  # minimum role; teacher/admin pass via hierarchy

st.set_page_config(page_title="Timetable — SmartEdVision", page_icon="🗓️", layout="wide")

role = st.session_state.get("role", "student")
user_id = st.session_state.get("user_id", "")

st.title("🗓️ Timetable")
st.divider()

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
today_day = datetime.date.today().strftime("%A")
# Default to today if it's a weekday, otherwise Monday
default_day = today_day if today_day in DAYS else "Monday"

# =============================================================================
# STUDENT VIEW
# =============================================================================
if role == "student":
    st.subheader("📅 Your Daily Schedule")

    selected_day = st.selectbox(
        "Select Day",
        options=DAYS,
        index=DAYS.index(default_day),
        key="student_day_selector",
    )

    schedule = timetable_service.get_student_schedule(user_id, selected_day)

    if schedule and isinstance(schedule[0], dict) and "error" in schedule[0]:
        st.error("Failed to load your schedule. Please try again later.")
    elif not schedule:
        st.info(f"No classes scheduled for {selected_day}.")
    else:
        rows = []
        for entry in schedule:
            subject_info = entry.get("subjects") or {}
            subject_name = (
                subject_info.get("name", "Unknown")
                if isinstance(subject_info, dict)
                else "Unknown"
            )
            rows.append(
                {
                    "Subject": subject_name,
                    "Room": entry.get("room_number", "—"),
                    "Start Time": str(entry.get("start_time", ""))[:5],
                    "End Time": str(entry.get("end_time", ""))[:5],
                }
            )
        st.dataframe(rows, use_container_width=True, hide_index=True)

    # Free period markers (Requirement 8.3)
    today_str = datetime.date.today().isoformat()
    # Derive a date string for the selected day in the current week
    today_date = datetime.date.today()
    today_weekday = today_date.weekday()  # 0=Monday
    selected_weekday = DAYS.index(selected_day)
    delta = selected_weekday - today_weekday
    selected_date = today_date + datetime.timedelta(days=delta)
    selected_date_str = selected_date.isoformat()

    free_periods = timetable_service.get_free_periods(user_id, selected_date_str)

    if free_periods:
        st.subheader("🕐 Free Periods")
        free_rows = [
            {
                "Start Time": fp.get("start", ""),
                "End Time": fp.get("end", ""),
                "Duration": "60 min",
            }
            for fp in free_periods
        ]
        st.dataframe(free_rows, use_container_width=True, hide_index=True)
    else:
        st.info(f"No free periods on {selected_day}.")


# =============================================================================
# TEACHER VIEW
# =============================================================================
elif role == "teacher":
    st.subheader("📖 Your Class Schedule")

    selected_day = st.selectbox(
        "Select Day",
        options=DAYS,
        index=DAYS.index(default_day),
        key="teacher_day_selector",
    )

    try:
        supabase = get_client()

        # Requirement 12.3: timetable entries where subject.teacher_id = user_id
        timetable_resp = (
            supabase.table("timetable")
            .select(
                "id, section, day, start_time, end_time, room_number, "
                "subjects(id, name, code, department, semester, teacher_id)"
            )
            .eq("day", selected_day)
            .order("start_time")
            .execute()
        )
        all_entries = timetable_resp.data or []

        # Filter to only entries where the subject belongs to this teacher
        teacher_entries = [
            e
            for e in all_entries
            if isinstance(e.get("subjects"), dict)
            and e["subjects"].get("teacher_id") == user_id
        ]

        if not teacher_entries:
            st.info(f"No classes assigned to you on {selected_day}.")
        else:
            rows = []
            for entry in teacher_entries:
                subject_info = entry.get("subjects") or {}
                rows.append(
                    {
                        "Subject": subject_info.get("name", "Unknown"),
                        "Section": entry.get("section", "—"),
                        "Room": entry.get("room_number", "—"),
                        "Start Time": str(entry.get("start_time", ""))[:5],
                        "End Time": str(entry.get("end_time", ""))[:5],
                    }
                )
            st.dataframe(rows, use_container_width=True, hide_index=True)

    except Exception:
        st.error("Failed to load your schedule. Please try again later.")


# =============================================================================
# ADMIN VIEW
# =============================================================================
elif role == "admin":
    st.subheader("⚙️ Create Timetable Entry")

    # Fetch subjects for the selector
    try:
        supabase = get_client()
        subjects_resp = (
            supabase.table("subjects")
            .select("id, name, code")
            .order("name")
            .execute()
        )
        subjects = subjects_resp.data or []
    except Exception:
        subjects = []
        st.error("Failed to load subjects. Please try again later.")

    subject_options = {f"{s['name']} ({s['code']})": s["id"] for s in subjects}

    with st.form("create_timetable_entry"):
        st.markdown("**New Timetable Entry**")

        if subject_options:
            selected_subject_label = st.selectbox(
                "Subject",
                options=list(subject_options.keys()),
            )
        else:
            st.warning("No subjects found. Please add subjects first.")
            selected_subject_label = None

        section = st.text_input("Section", placeholder="e.g. A, B, CS-3A")

        day_of_week = st.selectbox(
            "Day of Week",
            options=DAYS,
            index=DAYS.index(default_day),
        )

        col1, col2 = st.columns(2)
        with col1:
            start_time = st.time_input("Start Time", value=datetime.time(9, 0))
        with col2:
            end_time = st.time_input("End Time", value=datetime.time(10, 0))

        room_number = st.text_input("Room Number", placeholder="e.g. 101, Lab-3")

        submitted = st.form_submit_button("Create Entry", use_container_width=True)

    if submitted:
        # Validate inputs
        if not selected_subject_label:
            st.error("Please select a subject.")
        elif not section.strip():
            st.error("Section cannot be empty.")
        elif not room_number.strip():
            st.error("Room number cannot be empty.")
        elif start_time >= end_time:
            st.error("Start time must be before end time.")
        else:
            subject_id = subject_options[selected_subject_label]
            try:
                supabase = get_client()
                insert_resp = (
                    supabase.table("timetable")
                    .insert(
                        {
                            "subject_id": subject_id,
                            "section": section.strip(),
                            "day": day_of_week,
                            "start_time": start_time.strftime("%H:%M:%S"),
                            "end_time": end_time.strftime("%H:%M:%S"),
                            "room_number": room_number.strip(),
                        }
                    )
                    .execute()
                )
                if insert_resp.data:
                    st.success(
                        f"Timetable entry created: {selected_subject_label} — "
                        f"{day_of_week}, {start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}, "
                        f"Room {room_number.strip()}, Section {section.strip()}"
                    )
                else:
                    st.error("Failed to create timetable entry. Please try again.")
            except Exception as exc:
                st.error(f"An error occurred: {exc}")

    st.divider()

    # Show existing timetable entries for admin overview
    st.subheader("📋 Existing Timetable Entries")

    view_day = st.selectbox(
        "Filter by Day",
        options=["All"] + DAYS,
        index=0,
        key="admin_view_day",
    )

    try:
        supabase = get_client()
        query = supabase.table("timetable").select(
            "id, section, day, start_time, end_time, room_number, subjects(name, code)"
        )
        if view_day != "All":
            query = query.eq("day", view_day)
        existing_resp = query.order("day").order("start_time").execute()
        existing = existing_resp.data or []

        if not existing:
            st.info("No timetable entries found.")
        else:
            rows = []
            for entry in existing:
                subject_info = entry.get("subjects") or {}
                rows.append(
                    {
                        "ID": entry.get("id", ""),
                        "Subject": subject_info.get("name", "Unknown")
                        if isinstance(subject_info, dict)
                        else "Unknown",
                        "Code": subject_info.get("code", "—")
                        if isinstance(subject_info, dict)
                        else "—",
                        "Section": entry.get("section", "—"),
                        "Day": entry.get("day", "—"),
                        "Start Time": str(entry.get("start_time", ""))[:5],
                        "End Time": str(entry.get("end_time", ""))[:5],
                        "Room": entry.get("room_number", "—"),
                    }
                )
            st.dataframe(rows, use_container_width=True, hide_index=True)

    except Exception:
        st.error("Failed to load existing timetable entries. Please try again later.")
