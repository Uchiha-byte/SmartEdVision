"""
Admin page for SmartEdVision.

Provides three management sections:
  1. User Management — view, filter, and delete users
  2. Geo-Fence Configuration — view and update campus boundaries
  3. Face Enrollment Management — view and clear student face enrollments

Requirements: 10.3, 10.4, 10.5, 5.7
"""
import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("admin")

st.set_page_config(page_title="Admin — SmartEdVision", page_icon="⚙️", layout="wide")

st.title("⚙️ Admin Panel")
st.divider()

tab_users, tab_geofence, tab_faces = st.tabs([
    "👥 User Management",
    "📍 Geo-Fence Configuration",
    "🎭 Face Enrollment Management",
])

# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — User Management (Req 10.3, 10.4)
# ─────────────────────────────────────────────────────────────────────────────
with tab_users:
    st.subheader("User Management")

    try:
        supabase = get_client()
        users_resp = (
            supabase.table("profiles")
            .select("id, full_name, email, role, department, created_at")
            .order("created_at", desc=True)
            .execute()
        )
        users = users_resp.data or []
    except Exception:
        users = []
        st.error("Failed to load users. Please try again later.")

    # Filter input
    filter_text = st.text_input(
        "Filter by name or email",
        placeholder="Type to search...",
        key="user_filter",
    )

    if filter_text:
        q = filter_text.lower()
        users = [
            u for u in users
            if q in (u.get("full_name") or "").lower()
            or q in (u.get("email") or "").lower()
        ]

    if users:
        import pandas as pd

        df = pd.DataFrame(users)[["full_name", "email", "role", "department", "created_at"]]
        df.columns = ["Full Name", "Email", "Role", "Department", "Registered At"]
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Delete User")

        user_options = {f"{u['full_name']} ({u['email']})": u for u in users}
        selected_label = st.selectbox(
            "Select user to delete",
            options=list(user_options.keys()),
            key="delete_user_select",
        )
        selected_user = user_options[selected_label]

        # Confirmation pattern: warning + confirm button
        st.warning(
            f"⚠️ You are about to permanently delete **{selected_user['full_name']}** "
            f"({selected_user['email']}). This will remove all their data including "
            f"attendance records, face encodings, and recommendations."
        )

        if st.button("Confirm Delete", type="primary", key="confirm_delete_btn"):
            try:
                supabase = get_client()
                supabase.table("profiles").delete().eq("id", selected_user["id"]).execute()
                st.success(f"User '{selected_user['full_name']}' has been deleted.")
                st.rerun()
            except Exception as e:
                st.error(f"Failed to delete user: {e}")
    else:
        st.info("No users found matching your filter." if filter_text else "No users found.")

# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — Geo-Fence Configuration (Req 5.7, 10.5)
# ─────────────────────────────────────────────────────────────────────────────
with tab_geofence:
    st.subheader("Geo-Fence Configuration")

    try:
        supabase = get_client()
        fences_resp = (
            supabase.table("geo_fence")
            .select("id, name, center_latitude, center_longitude, radius_meters, is_active")
            .order("id")
            .execute()
        )
        fences = fences_resp.data or []
    except Exception:
        fences = []
        st.error("Failed to load geo-fence settings. Please try again later.")

    if fences:
        st.write("**Current Active Geo-Fences:**")
        import pandas as pd

        df_fences = pd.DataFrame(fences)[
            ["name", "center_latitude", "center_longitude", "radius_meters", "is_active"]
        ]
        df_fences.columns = ["Name", "Latitude", "Longitude", "Radius (m)", "Active"]
        st.dataframe(df_fences, use_container_width=True, hide_index=True)
    else:
        st.info("No geo-fence records found. Create one below.")

    st.divider()
    st.write("**Add / Update Geo-Fence:**")

    # Pre-fill from first existing fence if available
    existing = fences[0] if fences else {}

    with st.form("geofence_form"):
        fence_name = st.text_input(
            "Campus Name",
            value=existing.get("name", ""),
            placeholder="e.g. Main Campus",
        )
        col_lat, col_lng = st.columns(2)
        with col_lat:
            center_lat = st.number_input(
                "Center Latitude",
                value=float(existing.get("center_latitude", 0.0)),
                format="%.6f",
                step=0.000001,
            )
        with col_lng:
            center_lng = st.number_input(
                "Center Longitude",
                value=float(existing.get("center_longitude", 0.0)),
                format="%.6f",
                step=0.000001,
            )
        radius = st.number_input(
            "Radius (meters)",
            value=float(existing.get("radius_meters", 500.0)),
            min_value=10.0,
            step=10.0,
        )
        is_active = st.checkbox("Active", value=bool(existing.get("is_active", True)))

        submitted = st.form_submit_button("Save Geo-Fence", type="primary")

    if submitted:
        if not fence_name.strip():
            st.error("Campus name is required.")
        else:
            try:
                supabase = get_client()
                payload = {
                    "name": fence_name.strip(),
                    "center_latitude": center_lat,
                    "center_longitude": center_lng,
                    "radius_meters": radius,
                    "is_active": is_active,
                }
                if existing.get("id"):
                    # Update existing record
                    supabase.table("geo_fence").update(payload).eq("id", existing["id"]).execute()
                    st.success(f"Geo-fence '{fence_name}' updated successfully.")
                else:
                    # Insert new record
                    supabase.table("geo_fence").insert(payload).execute()
                    st.success(f"Geo-fence '{fence_name}' created successfully.")
                st.rerun()
            except Exception as e:
                st.error(f"Failed to save geo-fence: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 — Face Enrollment Management (Req 5.7)
# ─────────────────────────────────────────────────────────────────────────────
with tab_faces:
    st.subheader("Face Enrollment Management")

    try:
        supabase = get_client()

        # Fetch all students
        students_resp = (
            supabase.table("profiles")
            .select("id, full_name, email, department")
            .eq("role", "student")
            .order("full_name")
            .execute()
        )
        students = students_resp.data or []

        # Fetch all enrolled face records (just user_id counts)
        faces_resp = (
            supabase.table("faces")
            .select("user_id")
            .execute()
        )
        enrolled_ids = {row["user_id"] for row in (faces_resp.data or [])}

    except Exception:
        students = []
        enrolled_ids = set()
        st.error("Failed to load enrollment data. Please try again later.")

    if not students:
        st.info("No students found.")
    else:
        # Build display rows
        rows = []
        for s in students:
            rows.append({
                "Name": s.get("full_name", ""),
                "Email": s.get("email", ""),
                "Department": s.get("department", ""),
                "Enrolled": "✅ Yes" if s["id"] in enrolled_ids else "❌ No",
            })

        import pandas as pd

        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.divider()
        st.write("**Clear Face Enrollment:**")

        enrolled_students = [s for s in students if s["id"] in enrolled_ids]

        if not enrolled_students:
            st.info("No students have face enrollments to clear.")
        else:
            student_options = {
                f"{s['full_name']} ({s['email']})": s for s in enrolled_students
            }
            selected_student_label = st.selectbox(
                "Select student to clear enrollment",
                options=list(student_options.keys()),
                key="clear_face_select",
            )
            selected_student = student_options[selected_student_label]

            st.warning(
                f"⚠️ This will delete all face encodings for **{selected_student['full_name']}**. "
                f"They will need to re-enroll before using face attendance."
            )

            if st.button("Clear Enrollment", type="primary", key="confirm_clear_face_btn"):
                try:
                    supabase = get_client()
                    supabase.table("faces").delete().eq("user_id", selected_student["id"]).execute()
                    st.success(
                        f"Face enrollment cleared for '{selected_student['full_name']}'. "
                        f"They can now re-enroll."
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to clear enrollment: {e}")
