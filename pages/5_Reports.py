"""
Reports page for SmartEdVision.

Allows teachers and admins to generate and download PDF or Excel attendance
reports for a selected subject and date range.

Requirements: 11.1, 11.2, 11.3, 11.4
"""
import datetime

import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client
from services import report_service

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("teacher")  # teacher and admin pass via role hierarchy

st.set_page_config(page_title="Reports — SmartEdVision", page_icon="📊", layout="wide")

role = st.session_state.get("role", "teacher")
user_id = st.session_state.get("user_id", "")

st.title("📊 Attendance Reports")
st.divider()

# ── Subject selector ──────────────────────────────────────────────────────────
try:
    supabase = get_client()

    if role == "admin":
        # Admins see all subjects
        subjects_resp = (
            supabase.table("subjects")
            .select("id, name, code")
            .order("name")
            .execute()
        )
    else:
        # Teachers see only their own subjects
        subjects_resp = (
            supabase.table("subjects")
            .select("id, name, code")
            .eq("teacher_id", user_id)
            .order("name")
            .execute()
        )

    subjects = subjects_resp.data or []

except Exception:
    subjects = []
    st.error("Failed to load subjects. Please try again later.")

if not subjects:
    st.warning("No subjects found. Please ensure subjects are assigned to your account.")
    st.stop()

subject_options = {f"{s['name']} ({s['code']})": s for s in subjects}

selected_label = st.selectbox(
    "Select Subject",
    options=list(subject_options.keys()),
    key="report_subject",
)

selected_subject = subject_options[selected_label]
subject_id = selected_subject["id"]
subject_code = selected_subject["code"]

# ── Date range pickers ────────────────────────────────────────────────────────
col1, col2 = st.columns(2)
with col1:
    from_date = st.date_input(
        "From Date",
        value=datetime.date.today() - datetime.timedelta(days=30),
        key="report_from_date",
    )
with col2:
    to_date = st.date_input(
        "To Date",
        value=datetime.date.today(),
        key="report_to_date",
    )

if from_date > to_date:
    st.error("'From Date' must be on or before 'To Date'.")
    st.stop()

from_date_str = from_date.isoformat()
to_date_str = to_date.isoformat()

st.divider()

# ── Download buttons ──────────────────────────────────────────────────────────
col_pdf, col_excel = st.columns(2)

with col_pdf:
    st.subheader("📄 PDF Report")
    if st.button("Generate PDF", use_container_width=True, key="gen_pdf"):
        try:
            pdf_bytes = report_service.generate_pdf_report(subject_id, from_date_str, to_date_str)
            filename = report_service.get_report_filename(subject_code, from_date_str, to_date_str, "pdf")
            st.download_button(
                label="⬇️ Download PDF",
                data=pdf_bytes,
                file_name=filename,
                mime="application/pdf",
                use_container_width=True,
                key="download_pdf",
            )
        except ValueError as e:
            st.warning(str(e))
        except Exception:
            st.error("Failed to generate PDF report. Please try again later.")

with col_excel:
    st.subheader("📊 Excel Report")
    if st.button("Generate Excel", use_container_width=True, key="gen_excel"):
        try:
            excel_bytes = report_service.generate_excel_report(subject_id, from_date_str, to_date_str)
            filename = report_service.get_report_filename(subject_code, from_date_str, to_date_str, "xlsx")
            st.download_button(
                label="⬇️ Download Excel",
                data=excel_bytes,
                file_name=filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="download_excel",
            )
        except ValueError as e:
            st.warning(str(e))
        except Exception:
            st.error("Failed to generate Excel report. Please try again later.")
