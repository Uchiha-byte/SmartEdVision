"""
SmartEdVision — Login / Register entry point.
"""
import streamlit as st
from services import auth_service
from utils import ui

st.set_page_config(
    page_title="SmartEdVision — Login",
    page_icon="🎓",
    layout="centered",
)

# Inject custom premium styling
ui.inject_custom_css()

if st.session_state.get("token"):
    st.switch_page("pages/1_Dashboard.py")

st.title("🎓 SmartEdVision")
st.caption("AI-Powered Attendance & Productivity System")
st.divider()

login_tab, register_tab = st.tabs(["Login", "Register"])

with login_tab:
    with st.form("login_form"):
        st.subheader("Sign in")
        email    = st.text_input("Email", placeholder="you@example.com")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", width='stretch')

    if submitted:
        if not email or not password:
            st.error("Please enter both email and password.")
        else:
            with st.spinner("Signing in..."):
                result = auth_service.login(email, password)
            if result["success"]:
                st.switch_page("pages/1_Dashboard.py")
            else:
                st.error(result.get("message", "Login failed. Please try again."))

# —— Register
with register_tab:
    with st.form("register_form"):
        st.subheader("Create account")

        reg_email     = st.text_input("Email *", placeholder="you@example.com", key="reg_email")
        reg_password  = st.text_input("Password *", type="password", key="reg_password")
        reg_full_name = st.text_input("Full Name *", placeholder="Jane Doe")
        reg_role      = st.selectbox("Role *", ["student", "teacher", "admin"], format_func=str.capitalize)

        st.divider()

        col1, col2 = st.columns(2)
        with col1:
            reg_roll   = st.text_input("Roll Number", placeholder="e.g. CS2021001")
            reg_dept   = st.text_input("Department",  placeholder="Computer Science")
            reg_sem    = st.number_input("Semester / Year", min_value=1, max_value=12,
                                         value=None, step=1, placeholder="e.g. 3")
        with col2:
            reg_section = st.text_input("Section", placeholder="e.g. A")

        reg_submitted = st.form_submit_button("Register", width='stretch')

    if reg_submitted:
        if not reg_email or not reg_password or not reg_full_name:
            st.error("Email, password, and full name are required.")
        else:
            kwargs = {}
            if reg_roll:    kwargs["roll_number"] = reg_roll.strip()
            if reg_dept:    kwargs["department"]  = reg_dept.strip()
            if reg_sem:     kwargs["semester"]    = int(reg_sem)
            if reg_section: kwargs["section"]     = reg_section.strip()

            with st.spinner("Creating account..."):
                result = auth_service.register(
                    email=reg_email, password=reg_password,
                    full_name=reg_full_name, role=reg_role, **kwargs,
                )
            if result["success"]:
                st.success("Account created! Check your email to confirm, then log in.")
            else:
                st.error(result.get("message", "Registration failed. Please try again."))

