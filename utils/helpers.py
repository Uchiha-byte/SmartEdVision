"""
Streamlit navigation guard helpers.

Provides `require_auth()` and `require_role()` functions that protect pages
by checking `st.session_state` and halting execution via `st.stop()` when
the required conditions are not met.
"""
import streamlit as st


def require_auth() -> None:
    """Redirect to the login page if no valid session token is present.

    Checks for a non-empty ``token`` key in ``st.session_state``.
    If missing or falsy, displays an error and calls ``st.stop()``.

    Requirements: 1.6
    """
    if not st.session_state.get("token"):
        st.error("You must be logged in to access this page.")
        st.switch_page("app.py")
        st.stop()


def require_role(role: str) -> None:
    """Halt page rendering if the authenticated user does not have the required role.

    Must be called *after* ``require_auth()`` so that a valid session is
    guaranteed to exist.

    Args:
        role: The role string required to view this page
              (``"student"``, ``"teacher"``, or ``"admin"``).

    Requirements: 1.7
    """
    current_role = st.session_state.get("role", "")

    # Admin can access everything; teacher can access teacher + student pages
    role_hierarchy = {"admin": 3, "teacher": 2, "student": 1}
    required_level = role_hierarchy.get(role, 0)
    current_level = role_hierarchy.get(current_role, 0)

    if current_level < required_level:
        st.error(f"Access denied. Required role: {role}")
        st.stop()


def format_time(time_val) -> str:
    """Convert a time object or string (HH:MM:SS) to 12-hour format (HH:MM AM/PM)."""
    if not time_val:
        return "—"
    import datetime
    try:
        if isinstance(time_val, str):
            # Handles HH:MM:SS or HH:MM
            t = datetime.datetime.strptime(time_val[:5], "%H:%M")
        else:
            # Assume it's a datetime.time or datetime.datetime object
            t = time_val
        return t.strftime("%I:%M %p")
    except Exception:
        return str(time_val)
