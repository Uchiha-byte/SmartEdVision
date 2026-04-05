"""
Dashboard page for SmartEdVision.

Role-aware rendering:
  - student: attendance stats, today's timetable, pending AI recommendations
  - teacher: assigned subjects, today's classes, quick link to QR page
  - admin: system-wide stats, weekly attendance trend chart

Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 9.1, 9.3, 10.1, 10.2
"""
import datetime

import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client
from services import attendance_service, timetable_service

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("student")  # minimum role; teacher/admin pass via hierarchy

st.set_page_config(page_title="Dashboard — SmartEdVision", page_icon="🎓", layout="wide")

role = st.session_state.get("role", "student")
user_id = st.session_state.get("user_id", "")
profile = st.session_state.get("profile", {})
full_name = profile.get("full_name", "User") if profile else "User"

st.title(f"🎓 Dashboard — {full_name}")
st.divider()

# =============================================================================
# NOTIFICATIONS PANEL (Requirement 13.3)
# =============================================================================
try:
    supabase = get_client()
    unread_resp = (
        supabase.table("notifications")
        .select("id, title, message, type, created_at")
        .eq("user_id", user_id)
        .eq("is_read", False)
        .order("created_at", desc=True)
        .execute()
    )
    unread_notifications = unread_resp.data or []
except Exception:
    unread_notifications = []

unread_count = len(unread_notifications)
bell_label = f"🔔 Notifications ({unread_count} unread)" if unread_count > 0 else "🔔 Notifications (none)"

with st.expander(bell_label, expanded=False):
    if not unread_notifications:
        st.info("You have no unread notifications.")
    else:
        type_icons = {
            "attendance_warning": "⚠️",
            "recommendation": "🤖",
        }
        for notif in unread_notifications:
            icon = type_icons.get(notif.get("type", ""), "📢")
            st.markdown(f"**{icon} {notif.get('title', 'Notification')}**")
            st.write(notif.get("message", ""))
            st.caption(f"Type: `{notif.get('type', '—')}` · {notif.get('created_at', '')[:10]}")
            st.divider()

        if st.button("✅ Mark all as read", key="mark_all_read"):
            try:
                notif_ids = [n["id"] for n in unread_notifications]
                supabase = get_client()
                supabase.table("notifications").update({"is_read": True}).in_("id", notif_ids).execute()
                st.success("All notifications marked as read.")
                st.rerun()
            except Exception:
                st.error("Failed to mark notifications as read. Please try again.")

st.divider()

today = datetime.date.today()
today_str = today.isoformat()
day_name = today.strftime("%A")

# =============================================================================
# STUDENT VIEW
# =============================================================================
if role == "student":

    # ── 8.1 / 8.2: Attendance stats ──────────────────────────────────────────
    st.subheader("📊 Attendance Overview")

    stats = attendance_service.get_student_stats(user_id)

    if stats.get("success") is False:
        st.error(stats.get("message", "Failed to load attendance stats."))
    else:
        overall_pct = stats.get("percentage", 0.0)
        total = stats.get("total", 0)
        present = stats.get("present", 0)

        # 8.5: Warning if below 75%
        if overall_pct < 75.0:
            st.warning(
                f"⚠️ Your overall attendance is **{overall_pct:.1f}%**, which is below the "
                f"required 75%. Please attend more classes to avoid academic penalties."
            )

        col1, col2, col3 = st.columns(3)
        col1.metric("Overall Attendance", f"{overall_pct:.1f}%")
        col2.metric("Classes Attended", present)
        col3.metric("Total Classes", total)

        # 8.2: Subject-wise breakdown
        by_subject = stats.get("by_subject", [])
        if by_subject:
            st.subheader("📚 Subject-wise Attendance")
            subject_rows = [
                {
                    "Subject": s.get("subject_name", "Unknown"),
                    "Attended": s.get("present", 0),
                    "Total": s.get("total", 0),
                    "Attendance %": f"{s.get('percentage', 0.0):.1f}%",
                }
                for s in by_subject
            ]
            st.dataframe(subject_rows, use_container_width=True, hide_index=True)
        else:
            st.info("No subject-wise attendance data available yet.")

    st.divider()

    # ── 8.3: Today's timetable ────────────────────────────────────────────────
    st.subheader(f"🗓️ Today's Schedule — {day_name}, {today_str}")

    schedule = timetable_service.get_student_schedule(user_id, day_name)
    free_periods = timetable_service.get_free_periods(user_id, today_str)

    if schedule and isinstance(schedule[0], dict) and "error" in schedule[0]:
        st.error("Failed to load today's schedule.")
    elif not schedule:
        st.info("No classes scheduled for today.")
    else:
        schedule_rows = []
        for entry in schedule:
            subject_info = entry.get("subjects") or {}
            subject_name = subject_info.get("name", "Unknown") if isinstance(subject_info, dict) else "Unknown"
            schedule_rows.append({
                "Subject": subject_name,
                "Start": str(entry.get("start_time", ""))[:5],
                "End": str(entry.get("end_time", ""))[:5],
                "Room": entry.get("room_number", "—"),
            })
        st.dataframe(schedule_rows, use_container_width=True, hide_index=True)

    if free_periods:
        st.subheader("🕐 Free Periods Today")
        free_rows = [
            {"Start": fp.get("start", ""), "End": fp.get("end", ""), "Duration": "60 min"}
            for fp in free_periods
        ]
        st.dataframe(free_rows, use_container_width=True, hide_index=True)

    st.divider()

    # ── 8.4: Pending AI recommendations sorted by priority ───────────────────
    st.subheader("🤖 Pending AI Recommendations")

    priority_order = {"high": 0, "medium": 1, "low": 2}

    try:
        supabase = get_client()
        recs_resp = (
            supabase.table("recommendations")
            .select("title, description, type, subject, estimated_minutes, priority, reason")
            .eq("student_id", user_id)
            .eq("status", "pending")
            .execute()
        )
        recs = recs_resp.data or []
        recs.sort(key=lambda r: priority_order.get(r.get("priority", "low"), 2))

        if not recs:
            st.info("No pending recommendations. Visit the AI Tasks page to generate new ones.")
        else:
            for rec in recs:
                priority = rec.get("priority", "medium")
                icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(priority, "⚪")
                with st.expander(f"{icon} [{priority.upper()}] {rec.get('title', 'Recommendation')}"):
                    st.write(rec.get("description", ""))
                    col_a, col_b, col_c = st.columns(3)
                    col_a.caption(f"**Subject:** {rec.get('subject', '—')}")
                    col_b.caption(f"**Type:** {rec.get('type', '—')}")
                    col_c.caption(f"**Est. time:** {rec.get('estimated_minutes', '—')} min")
                    if rec.get("reason"):
                        st.caption(f"_Reason: {rec['reason']}_")
    except Exception:
        st.error("Failed to load recommendations. Please try again later.")


# =============================================================================
# TEACHER VIEW
# =============================================================================
elif role == "teacher":

    # ── 9.1: Assigned subjects ────────────────────────────────────────────────
    st.subheader("📖 Your Assigned Subjects")

    try:
        supabase = get_client()
        subjects_resp = (
            supabase.table("subjects")
            .select("id, name, code, department, semester")
            .eq("teacher_id", user_id)
            .execute()
        )
        subjects = subjects_resp.data or []

        if not subjects:
            st.info("No subjects assigned to you yet.")
        else:
            subject_rows = [
                {
                    "Name": s.get("name", ""),
                    "Code": s.get("code", ""),
                    "Department": s.get("department", "—"),
                    "Semester": s.get("semester", "—"),
                }
                for s in subjects
            ]
            st.dataframe(subject_rows, use_container_width=True, hide_index=True)

        st.divider()

        # ── 9.1: Today's classes ──────────────────────────────────────────────
        st.subheader(f"🗓️ Today's Classes — {day_name}, {today_str}")

        subject_ids = [s["id"] for s in subjects]
        if subject_ids:
            today_classes_resp = (
                supabase.table("timetable")
                .select("id, section, start_time, end_time, room_number, subjects(name, code)")
                .in_("subject_id", subject_ids)
                .eq("day", day_name)
                .order("start_time")
                .execute()
            )
            today_classes = today_classes_resp.data or []

            if not today_classes:
                st.info("No classes scheduled for today.")
            else:
                class_rows = []
                for cls in today_classes:
                    subject_info = cls.get("subjects") or {}
                    class_rows.append({
                        "Subject": subject_info.get("name", "Unknown") if isinstance(subject_info, dict) else "Unknown",
                        "Section": cls.get("section", "—"),
                        "Start": str(cls.get("start_time", ""))[:5],
                        "End": str(cls.get("end_time", ""))[:5],
                        "Room": cls.get("room_number", "—"),
                    })
                st.dataframe(class_rows, use_container_width=True, hide_index=True)
        else:
            st.info("No classes scheduled for today.")

    except Exception:
        st.error("Failed to load teacher data. Please try again later.")

    st.divider()

    # ── Quick link to QR generation page ─────────────────────────────────────
    st.subheader("⚡ Quick Actions")
    if st.button("📷 Generate QR Code for Attendance", use_container_width=True):
        st.switch_page("pages/9_Teacher_QR.py")


# =============================================================================
# ADMIN VIEW
# =============================================================================
elif role == "admin":

    # ── 10.1: System-wide stats ───────────────────────────────────────────────
    st.subheader("📈 System Overview")

    try:
        supabase = get_client()

        # Total students
        students_resp = (
            supabase.table("profiles")
            .select("id", count="exact")
            .eq("role", "student")
            .execute()
        )
        total_students = students_resp.count or 0

        # Total teachers
        teachers_resp = (
            supabase.table("profiles")
            .select("id", count="exact")
            .eq("role", "teacher")
            .execute()
        )
        total_teachers = teachers_resp.count or 0

        # System-wide average attendance
        all_attendance_resp = (
            supabase.table("attendance")
            .select("status")
            .execute()
        )
        all_records = all_attendance_resp.data or []
        total_records = len(all_records)
        present_records = sum(1 for r in all_records if r.get("status") == "Present")
        avg_attendance = round((present_records / total_records * 100), 1) if total_records > 0 else 0.0

        # Active recommendations
        active_recs_resp = (
            supabase.table("recommendations")
            .select("id", count="exact")
            .eq("status", "pending")
            .execute()
        )
        active_recs = active_recs_resp.count or 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Students", total_students)
        col2.metric("Total Teachers", total_teachers)
        col3.metric("Avg Attendance", f"{avg_attendance:.1f}%")
        col4.metric("Active Recommendations", active_recs)

    except Exception:
        st.error("Failed to load system stats. Please try again later.")

    st.divider()

    # ── 10.2: Weekly attendance trend chart ───────────────────────────────────
    st.subheader("📅 Weekly Attendance Trend")

    try:
        import plotly.graph_objects as go

        supabase = get_client()

        # Compute the current week's Monday–Sunday
        week_start = today - datetime.timedelta(days=today.weekday())  # Monday
        week_days = [week_start + datetime.timedelta(days=i) for i in range(7)]
        week_day_strs = [d.isoformat() for d in week_days]

        # Fetch attendance records for the current week
        week_attendance_resp = (
            supabase.table("attendance")
            .select("date, status")
            .gte("date", week_day_strs[0])
            .lte("date", week_day_strs[-1])
            .execute()
        )
        week_records = week_attendance_resp.data or []

        # Aggregate avg attendance per day
        day_totals: dict[str, dict] = {d: {"total": 0, "present": 0} for d in week_day_strs}
        for rec in week_records:
            rec_date = rec.get("date", "")
            if rec_date in day_totals:
                day_totals[rec_date]["total"] += 1
                if rec.get("status") == "Present":
                    day_totals[rec_date]["present"] += 1

        day_labels = [d.strftime("%a %d/%m") for d in week_days]
        day_pcts = []
        for d_str in week_day_strs:
            t = day_totals[d_str]["total"]
            p = day_totals[d_str]["present"]
            day_pcts.append(round((p / t * 100), 1) if t > 0 else 0.0)

        fig = go.Figure(
            data=[
                go.Bar(
                    x=day_labels,
                    y=day_pcts,
                    marker_color=[
                        "#2ecc71" if pct >= 75 else "#e74c3c" for pct in day_pcts
                    ],
                    text=[f"{pct:.1f}%" for pct in day_pcts],
                    textposition="outside",
                )
            ]
        )
        fig.update_layout(
            title="Average Attendance % per Day (Current Week)",
            xaxis_title="Day",
            yaxis_title="Attendance %",
            yaxis=dict(range=[0, 110]),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)

    except Exception:
        st.error("Failed to load weekly attendance chart. Please try again later.")
