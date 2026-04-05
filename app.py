"""
SmartEdVision — Streamlit entry point.

Renders the login/register page. If a valid session token is already present
in ``st.session_state``, the user is redirected to the dashboard immediately.

Requirements: 1.1, 1.2, 1.3, 1.5
"""
import streamlit as st

from services import auth_service

st.set_page_config(
    page_title="SmartEdVision — Login",
    page_icon="🎓",
    layout="centered",
)

# ── Redirect if already authenticated ────────────────────────────────────────
if st.session_state.get("token"):
    st.switch_page("pages/1_Dashboard.py")

# ── Page header ───────────────────────────────────────────────────────────────
st.title("🎓 SmartEdVision")
st.caption("AI-Powered Attendance & Productivity System")
st.divider()

# ── Developer bypass (testing only) ──────────────────────────────────────────
with st.expander("🛠️ Developer Mode", expanded=False):
    st.caption("Bypass login for local testing. Pick a role and jump straight to the dashboard.")
    dev_col1, dev_col2, dev_col3 = st.columns(3)
    with dev_col1:
        if st.button("👨‍🎓 Student", use_container_width=True):
            st.session_state["token"] = "dev-token"
            st.session_state["refresh_token"] = "dev-refresh"
            st.session_state["user_id"] = "00000000-0000-0000-0000-000000000001"
            st.session_state["role"] = "student"
            st.session_state["profile"] = {
                "id": "00000000-0000-0000-0000-000000000001",
                "full_name": "Dev Student",
                "email": "student@dev.local",
                "role": "student",
                "department": "Computer Science",
                "semester": 4,
                "section": "A",
                "interests": ["AI", "Web Dev"],
                "career_goal": "Software Engineer",
                "learning_style": "visual",
            }
            st.switch_page("pages/1_Dashboard.py")
    with dev_col2:
        if st.button("👨‍🏫 Teacher", use_container_width=True):
            st.session_state["token"] = "dev-token"
            st.session_state["refresh_token"] = "dev-refresh"
            st.session_state["user_id"] = "00000000-0000-0000-0000-000000000002"
            st.session_state["role"] = "teacher"
            st.session_state["profile"] = {
                "id": "00000000-0000-0000-0000-000000000002",
                "full_name": "Dev Teacher",
                "email": "teacher@dev.local",
                "role": "teacher",
                "department": "Computer Science",
            }
            st.switch_page("pages/1_Dashboard.py")
    with dev_col3:
        if st.button("👨‍💼 Admin", use_container_width=True):
            st.session_state["token"] = "dev-token"
            st.session_state["refresh_token"] = "dev-refresh"
            st.session_state["user_id"] = "00000000-0000-0000-0000-000000000003"
            st.session_state["role"] = "admin"
            st.session_state["profile"] = {
                "id": "00000000-0000-0000-0000-000000000003",
                "full_name": "Dev Admin",
                "email": "admin@dev.local",
                "role": "admin",
            }
            st.switch_page("pages/1_Dashboard.py")

st.divider()

# ── Login / Register tabs ─────────────────────────────────────────────────────
login_tab, register_tab = st.tabs(["Login", "Register"])

# ── Login tab ─────────────────────────────────────────────────────────────────
with login_tab:
    with st.form("login_form"):
        st.subheader("Sign in to your account")
        email = st.text_input("Email", placeholder="you@example.com")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", use_container_width=True)

    if submitted:
        if not email or not password:
            st.error("Please enter both email and password.")
        else:
            with st.spinner("Signing in…"):
                result = auth_service.login(email, password)
            if result["success"]:
                st.switch_page("pages/1_Dashboard.py")
            else:
                st.error(result.get("message", "Login failed. Please try again."))

# ── Register tab ──────────────────────────────────────────────────────────────
with register_tab:
    with st.form("register_form"):
        st.subheader("Create a new account")

        # Required fields
        reg_email = st.text_input("Email", placeholder="you@example.com", key="reg_email")
        reg_password = st.text_input("Password", type="password", key="reg_password")
        reg_full_name = st.text_input("Full Name", placeholder="Jane Doe")
        reg_role = st.selectbox(
            "Role",
            options=["student", "teacher", "admin"],
            format_func=str.capitalize,
        )

        st.divider()
        st.caption("Optional details")

        # Optional fields
        reg_department = st.text_input("Department", placeholder="Computer Science")
        reg_semester = st.number_input(
            "Semester", min_value=1, max_value=12, value=None, step=1,
            placeholder="e.g. 3",
        )
        reg_section = st.text_input("Section", placeholder="e.g. A")

        reg_submitted = st.form_submit_button("Register", use_container_width=True)

    if reg_submitted:
        if not reg_email or not reg_password or not reg_full_name:
            st.error("Email, password, and full name are required.")
        else:
            optional_kwargs = {}
            if reg_department:
                optional_kwargs["department"] = reg_department
            if reg_semester:
                optional_kwargs["semester"] = int(reg_semester)
            if reg_section:
                optional_kwargs["section"] = reg_section

            with st.spinner("Creating your account…"):
                result = auth_service.register(
                    email=reg_email,
                    password=reg_password,
                    full_name=reg_full_name,
                    role=reg_role,
                    **optional_kwargs,
                )

            if result["success"]:
                st.success(
                    "Account created! Please check your email to confirm your address, "
                    "then log in using the Login tab."
                )
            else:
                st.error(result.get("message", "Registration failed. Please try again."))
