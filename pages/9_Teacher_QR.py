"""
Teacher QR Code Generation page for SmartEdVision.

Allows teachers to:
  1. Generate a time-limited QR code for a class session.
  2. Manually mark attendance for individual students.

Requirements: 4.1, 4.2, 4.3, 9.4, 9.5
"""
import base64
import datetime

import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client
from services import qr_service, attendance_service

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("teacher")

st.set_page_config(page_title="Teacher QR — SmartEdVision", page_icon="📷", layout="wide")

user_id = st.session_state.get("user_id", "")
profile = st.session_state.get("profile", {})
full_name = profile.get("full_name", "Teacher") if profile else "Teacher"

st.title(f"📷 QR Code Attendance — {full_name}")
st.divider()

supabase = get_client()
today = datetime.date.today()
day_name = today.strftime("%A")

# =============================================================================
# SECTION 1: QR Code Generation (Requirements 4.1, 4.2, 4.3, 9.4)
# =============================================================================
st.subheader("🔲 Generate QR Code")

# ── Subject selector ──────────────────────────────────────────────────────────
try:
    subjects_resp = (
        supabase.table("subjects")
        .select("id, name, code")
        .eq("teacher_id", user_id)
        .execute()
    )
    subjects = subjects_resp.data or []
except Exception:
    subjects = []
    st.error("Failed to load subjects. Please try again.")

if not subjects:
    st.info("No subjects assigned to you. Contact an admin to assign subjects.")
else:
    subject_options = {f"{s['name']} ({s['code']})": s for s in subjects}
    selected_subject_label = st.selectbox(
        "Select Subject",
        options=list(subject_options.keys()),
        key="qr_subject_select",
    )
    selected_subject = subject_options[selected_subject_label]
    subject_id = selected_subject["id"]

    # ── Timetable slot selector ───────────────────────────────────────────────
    try:
        slots_resp = (
            supabase.table("timetable")
            .select("id, section, start_time, end_time, room_number")
            .eq("subject_id", subject_id)
            .eq("day", day_name)
            .order("start_time")
            .execute()
        )
        slots = slots_resp.data or []
    except Exception:
        slots = []
        st.error("Failed to load timetable slots. Please try again.")

    if not slots:
        st.info(f"No timetable slots found for {selected_subject_label} on {day_name}.")
    else:
        slot_options = {
            f"{s['start_time'][:5]} – {s['end_time'][:5]} | Section {s['section']} | Room {s.get('room_number', '—')}": s
            for s in slots
        }
        selected_slot_label = st.selectbox(
            "Select Timetable Slot",
            options=list(slot_options.keys()),
            key="qr_slot_select",
        )
        selected_slot = slot_options[selected_slot_label]
        timetable_id = selected_slot["id"]

        # ── Generate QR button ────────────────────────────────────────────────
        if st.button("🔲 Generate QR", type="primary", use_container_width=True):
            with st.spinner("Generating QR code..."):
                result = qr_service.generate_qr(user_id, subject_id, timetable_id)

            if result.get("success") is False:
                st.error(result.get("message", "Failed to generate QR code."))
            else:
                st.session_state["qr_generated_at"] = datetime.datetime.now()
                st.session_state["qr_image"] = result.get("qr_image", "")
                st.session_state["qr_session_id"] = result.get("session_id", "")
                st.success("QR code generated! Students can now scan it to mark attendance.")

        # ── Display QR image and countdown ────────────────────────────────────
        if st.session_state.get("qr_image") and st.session_state.get("qr_generated_at"):
            qr_b64 = st.session_state["qr_image"]
            generated_at: datetime.datetime = st.session_state["qr_generated_at"]

            # Decode base64 to bytes for st.image
            try:
                qr_bytes = base64.b64decode(qr_b64)
                st.image(qr_bytes, caption="Scan this QR code to mark attendance", width=300)
            except Exception:
                st.error("Failed to display QR code image.")

            # Countdown timer using st.empty()
            timer_placeholder = st.empty()
            elapsed = (datetime.datetime.now() - generated_at).total_seconds()
            remaining = max(0, int(60 - elapsed))
            if remaining > 0:
                timer_placeholder.info(f"⏱️ QR code expires in **{remaining}** seconds")
            else:
                timer_placeholder.warning("⏰ QR code has expired. Click 'Generate QR' to create a new one.")

st.divider()

# =============================================================================
# SECTION 2: Manual Attendance Marking (Requirement 9.5)
# =============================================================================
st.subheader("✏️ Manual Attendance Marking")

# ── Student selector ──────────────────────────────────────────────────────────
try:
    students_resp = (
        supabase.table("profiles")
        .select("id, full_name, email")
        .eq("role", "student")
        .order("full_name")
        .execute()
    )
    students = students_resp.data or []
except Exception:
    students = []
    st.error("Failed to load student list. Please try again.")

if not students:
    st.info("No students found in the system.")
else:
    student_options = {f"{s['full_name']} ({s.get('email', '—')})": s for s in students}
    selected_student_label = st.selectbox(
        "Select Student",
        options=list(student_options.keys()),
        key="manual_student_select",
    )
    selected_student = student_options[selected_student_label]
    student_id = selected_student["id"]

    # ── Status dropdown ───────────────────────────────────────────────────────
    status = st.selectbox(
        "Attendance Status",
        options=["Present", "Absent", "Late"],
        key="manual_status_select",
    )

    # ── Subject and slot selectors for manual marking ─────────────────────────
    if subjects:
        manual_subject_label = st.selectbox(
            "Subject",
            options=list(subject_options.keys()),
            key="manual_subject_select",
        )
        manual_subject = subject_options[manual_subject_label]
        manual_subject_id = manual_subject["id"]

        try:
            manual_slots_resp = (
                supabase.table("timetable")
                .select("id, section, start_time, end_time")
                .eq("subject_id", manual_subject_id)
                .eq("day", day_name)
                .order("start_time")
                .execute()
            )
            manual_slots = manual_slots_resp.data or []
        except Exception:
            manual_slots = []

        if not manual_slots:
            st.info(f"No timetable slots found for {manual_subject_label} on {day_name}.")
        else:
            manual_slot_options = {
                f"{s['start_time'][:5]} – {s['end_time'][:5]} | Section {s['section']}": s
                for s in manual_slots
            }
            manual_slot_label = st.selectbox(
                "Timetable Slot",
                options=list(manual_slot_options.keys()),
                key="manual_slot_select",
            )
            manual_slot = manual_slot_options[manual_slot_label]
            manual_timetable_id = manual_slot["id"]

            # ── Mark Attendance button ────────────────────────────────────────
            if st.button("✅ Mark Attendance", type="primary", use_container_width=True):
                with st.spinner("Marking attendance..."):
                    mark_result = attendance_service.mark_attendance(
                        student_id=student_id,
                        subject_id=manual_subject_id,
                        timetable_id=manual_timetable_id,
                        method="manual",
                    )

                if mark_result.get("success"):
                    st.success(
                        f"Attendance marked as **{status}** for "
                        f"**{selected_student['full_name']}** in "
                        f"**{manual_subject['name']}**."
                    )
                else:
                    error_code = mark_result.get("error", "")
                    if error_code == "already_marked":
                        st.warning(mark_result.get("message", "Attendance already recorded."))
                    else:
                        st.error(mark_result.get("message", "Failed to mark attendance. Please try again."))
    else:
        st.info("No subjects available for manual attendance marking.")
