"""
Authentication service for SmartEdVision.

Wraps Supabase Auth operations: register, login, logout,
get_current_user, and verify_token.

Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
"""
import logging
from typing import Any

import streamlit as st

from utils.supabase_client import get_client, get_service_client

logger = logging.getLogger(__name__)


class AuthError(Exception):
    """Raised when an authentication operation fails."""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def register(email: str, password: str, full_name: str, role: str, **kwargs) -> dict:
    """Register a new user and create a corresponding profiles row.

    Creates a Supabase Auth account and inserts a row into the `profiles`
    table with the supplied metadata.

    Args:
        email: User's email address.
        password: Plaintext password (Supabase hashes it server-side).
        full_name: Display name stored in profiles.
        role: One of "student", "teacher", or "admin".
        **kwargs: Optional profile fields (department, semester, section,
                  interests, career_goal, learning_style).

    Returns:
        {"success": True, "user": dict} on success, or
        {"success": False, "error": str, "message": str} on failure.

    Requirements: 1.1
    """
    # ── Input validation ──────────────────────────────────────────────────────
    if not email or "@" not in email:
        return {"success": False, "error": "invalid_email", "message": "Please enter a valid email address."}
    if not password or len(password) < 6:
        return {"success": False, "error": "weak_password", "message": "Password must be at least 6 characters."}
    if not full_name or not full_name.strip():
        return {"success": False, "error": "missing_name", "message": "Full name is required."}
    if role not in ("student", "teacher", "admin"):
        return {"success": False, "error": "invalid_role", "message": "Role must be student, teacher, or admin."}

    logger.debug("register() called — email=%s role=%s", email, role)

    try:
        supabase = get_client()

        # Create the auth account with role stored in user metadata
        auth_response = supabase.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {
                    "data": {
                        "full_name": full_name,
                        "role": role,
                    }
                },
            }
        )

        if not auth_response.user:
            return {
                "success": False,
                "error": "registration_failed",
                "message": "Registration failed. Please try again.",
            }

        user_id = auth_response.user.id
        logger.debug("register() — auth user created id=%s", user_id)

        # Build the profiles row
        profile_data: dict[str, Any] = {
            "id": user_id,
            "full_name": full_name,
            "role": role,
            "email": email,
        }

        # Merge optional fields
        optional_fields = [
            "roll_number",
            "department",
            "semester",
            "section",
            "interests",
            "career_goal",
            "learning_style",
        ]
        for field in optional_fields:
            if field in kwargs and kwargs[field] is not None:
                profile_data[field] = kwargs[field]

        logger.debug("register() — inserting profile: %s", profile_data)

        # Use service client to bypass RLS for the initial profile insert
        service = get_service_client()
        service.table("profiles").insert(profile_data).execute()

        logger.debug("register() — profile inserted successfully")

        return {
            "success": True,
            "user": {
                "id": user_id,
                "email": email,
                "full_name": full_name,
                "role": role,
            },
        }

    except Exception as exc:
        error_str = str(exc)
        logger.exception("Unexpected error in register()")

        # Surface rate-limit errors clearly
        if "429" in error_str or "Too Many Requests" in error_str or "security purposes" in error_str.lower():
            return {
                "success": False,
                "error": "rate_limited",
                "message": "Too many signup attempts. Please wait a minute and try again.",
            }
        # Surface email-already-exists
        if "already registered" in error_str.lower() or "already been registered" in error_str.lower():
            return {
                "success": False,
                "error": "email_exists",
                "message": "An account with this email already exists. Please log in instead.",
            }
        return {
            "success": False,
            "error": "internal_error",
            "message": f"Registration error: {error_str}",
        }


def login(email: str, password: str) -> dict:
    """Authenticate a user and populate st.session_state."""
    # ── Input validation ──────────────────────────────────────────────────────
    if not email or "@" not in email:
        return {"success": False, "error": "invalid_email", "message": "Please enter a valid email address."}
    if not password:
        return {"success": False, "error": "missing_password", "message": "Please enter your password."}

    logger.debug("login() called — email=%s", email)

    try:
        supabase = get_client()

        auth_response = supabase.auth.sign_in_with_password(
            {"email": email, "password": password}
        )

        if not auth_response.user or not auth_response.session:
            return {
                "success": False,
                "error": "invalid_credentials",
                "message": "Invalid email or password.",
            }

        user = auth_response.user
        session = auth_response.session
        access_token = session.access_token
        refresh_token = session.refresh_token
        user_id = user.id

        logger.debug("login() — auth OK user_id=%s", user_id)

        # Fetch the full profile row using service client to bypass RLS
        service = get_service_client()
        profile_response = (
            service.table("profiles").select("*").eq("id", user_id).single().execute()
        )
        profile = profile_response.data or {}

        # Role is stored in profiles; fall back to user metadata
        role = profile.get("role") or (
            user.user_metadata.get("role") if user.user_metadata else "student"
        )

        logger.debug("login() — profile fetched role=%s", role)

        # Populate session state
        st.session_state["token"] = access_token
        st.session_state["refresh_token"] = refresh_token
        st.session_state["user_id"] = user_id
        st.session_state["role"] = role
        st.session_state["profile"] = profile

        return {
            "success": True,
            "token": access_token,
            "role": role,
            "profile": profile,
        }

    except Exception as exc:
        error_str = str(exc)
        logger.exception("Unexpected error in login()")

        if "429" in error_str or "Too Many Requests" in error_str or "security purposes" in error_str.lower():
            return {
                "success": False,
                "error": "rate_limited",
                "message": "Too many login attempts. Please wait a minute and try again.",
            }
        if "invalid" in error_str.lower() or "credentials" in error_str.lower() or "Invalid login" in error_str:
            return {
                "success": False,
                "error": "invalid_credentials",
                "message": "Invalid email or password.",
            }
        return {
            "success": False,
            "error": "internal_error",
            "message": f"Login error: {error_str}",
        }


def logout(token: str) -> None:
    """Invalidate the current session and clear st.session_state.

    Calls ``supabase.auth.sign_out()`` to revoke the server-side session,
    then removes all SmartEdVision keys from ``st.session_state``.

    Args:
        token: The current JWT access token (used to set the session before
               signing out).

    Requirements: 1.4
    """
    try:
        supabase = get_client()
        supabase.auth.sign_out()
    except Exception:
        logger.exception("Error during sign_out(); clearing session anyway.")
    finally:
        for key in ["token", "refresh_token", "user_id", "role", "profile"]:
            st.session_state.pop(key, None)


def get_current_user(token: str) -> dict:
    """Return the profile dict for the owner of the supplied token.

    Args:
        token: A valid Supabase JWT access token.

    Returns:
        The full ``profiles`` row as a dict.

    Raises:
        AuthError: If the token is invalid, expired, or the profile cannot
                   be found (HTTP 401 equivalent).

    Requirements: 1.3
    """
    try:
        supabase = get_client()

        user_response = supabase.auth.get_user(token)

        if not user_response or not user_response.user:
            raise AuthError("Invalid or expired token.", status_code=401)

        user_id = user_response.user.id

        profile_response = (
            supabase.table("profiles").select("*").eq("id", user_id).single().execute()
        )

        if not profile_response.data:
            raise AuthError("User profile not found.", status_code=401)

        return profile_response.data

    except AuthError:
        raise
    except Exception as exc:
        logger.exception("Unexpected error in get_current_user()")
        raise AuthError(f"Authentication error: {exc}") from exc


def verify_token(token: str) -> dict:
    """Verify a JWT token and return the associated user dict.

    Args:
        token: A Supabase JWT access token to validate.

    Returns:
        The Supabase user object as a dict (id, email, user_metadata, …).

    Raises:
        AuthError: With status_code=401 if the token is missing, invalid,
                   or expired.

    Requirements: 1.3, 14.2
    """
    if not token:
        raise AuthError("No token provided.", status_code=401)

    try:
        supabase = get_client()

        user_response = supabase.auth.get_user(token)

        if not user_response or not user_response.user:
            raise AuthError("Invalid or expired token.", status_code=401)

        user = user_response.user
        return {
            "id": user.id,
            "email": user.email,
            "user_metadata": user.user_metadata or {},
            "role": (user.user_metadata or {}).get("role", "student"),
        }

    except AuthError:
        raise
    except Exception as exc:
        logger.exception("Unexpected error in verify_token()")
        raise AuthError(f"Token verification failed: {exc}") from exc
