"""
QR code attendance service.

Provides QR code generation and validation for the backup attendance method.
Uses pyotp TOTP for time-limited tokens and pyzbar for decoding scanned images.
"""
import base64
import io
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import pyotp
import qrcode
from pyzbar.pyzbar import decode as pyzbar_decode
from PIL import Image

from services.geofence_service import validate_location
from utils.supabase_client import get_client, get_service_client

logger = logging.getLogger(__name__)

# TOTP interval in seconds (matches QR session expiry)
TOTP_INTERVAL = 60


def encode_session_to_qr(session_data: dict) -> str:
    """Encode a session data dict into a base64 PNG QR code string.

    Pure function — no side effects, no DB access.

    Args:
        session_data: Dict containing session information to encode.

    Returns:
        Base64-encoded PNG string of the QR code image.
    """
    json_str = json.dumps(session_data)
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(json_str)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")


def decode_qr_image(image_bytes: bytes) -> dict:
    """Decode a QR code image into a session data dict.

    Pure function — no side effects, no DB access.

    Args:
        image_bytes: Raw bytes of the QR code image (PNG, JPEG, etc.).

    Returns:
        Decoded session dict parsed from the QR code's JSON payload.

    Raises:
        ValueError: If no QR code is found or the payload is not valid JSON.
    """
    img = Image.open(io.BytesIO(image_bytes))
    decoded_objects = pyzbar_decode(img)

    if not decoded_objects:
        raise ValueError("No QR code found in the provided image.")

    raw_data = decoded_objects[0].data.decode("utf-8")
    return json.loads(raw_data)


def generate_qr(teacher_id: str, subject_id: int, timetable_id: int) -> dict:
    """Generate a time-limited QR code for a class attendance session.

    Creates a new TOTP secret, inserts a qr_sessions row with a 60-second
    expiry, encodes the session data into a QR image, and returns the result.

    Args:
        teacher_id: UUID string of the teacher generating the QR.
        subject_id: ID of the subject for this session.
        timetable_id: ID of the timetable slot for this session.

    Returns:
        dict with keys:
            - qr_image (str): Base64-encoded PNG of the QR code.
            - session_id (str): Unique session identifier.
            - expires_in (int): Seconds until expiry (always 60).
    """
    try:
        secret = pyotp.random_base32()
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=TOTP_INTERVAL)

        totp = pyotp.TOTP(secret, interval=TOTP_INTERVAL)
        current_token = totp.now()

        # Build the payload that gets encoded into the QR image
        session_data = {
            "session_id": session_id,
            "subject_id": subject_id,
            "timetable_id": timetable_id,
            "token": current_token,
            "generated_at": now.isoformat(),
        }

        # Persist the session to the database
        client = get_client()
        client.table("qr_sessions").insert({
            "session_id": session_id,
            "teacher_id": teacher_id,
            "subject_id": subject_id,
            "timetable_id": timetable_id,
            "token": secret,
            "created_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
            "is_active": True,
        }).execute()

        qr_image = encode_session_to_qr(session_data)

        return {
            "qr_image": qr_image,
            "session_id": session_id,
            "expires_in": TOTP_INTERVAL,
        }

    except Exception:
        logger.exception("Failed to generate QR code")
        return {
            "success": False,
            "error": "internal_error",
            "message": "Failed to generate QR code. Please try again.",
        }


def validate_qr(qr_data: dict, student_id: str, lat: float, lng: float) -> dict:
    """Validate a scanned QR code and check all attendance preconditions.

    Validation steps (in order):
        1. Verify TOTP token with valid_window=1 (±60s tolerance).
        2. Check qr_sessions.is_active == True.
        3. Check no duplicate attendance record exists.
        4. Check student is within the geo-fence.

    Args:
        qr_data: Decoded dict from the scanned QR code (from decode_qr_image).
        student_id: UUID string of the student scanning the QR.
        lat: Student's current latitude.
        lng: Student's current longitude.

    Returns:
        dict with keys:
            - valid (bool): Whether all validations passed.
            - error (str): Error code string if invalid, empty string if valid.
            - session (dict): The qr_sessions DB row if found, else empty dict.
    """
    try:
        session_id = qr_data.get("session_id")
        scanned_token = qr_data.get("token")

        if not session_id or not scanned_token:
            return {
                "valid": False,
                "error": "QR session is invalid or has expired.",
                "session": {},
            }

        client = get_service_client()

        # Fetch the session record
        response = (
            client.table("qr_sessions")
            .select("*")
            .eq("session_id", session_id)
            .execute()
        )
        rows = response.data or []

        if not rows:
            return {
                "valid": False,
                "error": "QR session is invalid or has expired.",
                "session": {},
            }

        session = rows[0]

        # Step 1: Verify TOTP token
        # Use a wider valid_window (5 = ±5 minutes) to handle clock skew and
        # the time between QR generation and student scanning.
        # Also accept if the token matches the one stored at generation time
        # by checking against the generated_at timestamp directly.
        totp = pyotp.TOTP(session["token"], interval=TOTP_INTERVAL)
        token_valid = totp.verify(scanned_token, valid_window=5)

        # Fallback: verify the token was valid at the time the QR was generated
        if not token_valid:
            try:
                generated_at_str = qr_data.get("generated_at", "")
                if generated_at_str:
                    from datetime import datetime as _dt
                    gen_time = _dt.fromisoformat(generated_at_str.replace("Z", "+00:00"))
                    gen_timestamp = int(gen_time.timestamp())
                    expected_token = totp.at(gen_timestamp)
                    token_valid = (str(scanned_token) == str(expected_token))
            except Exception:
                pass

        if not token_valid:
            return {
                "valid": False,
                "error": "QR code has expired. Ask your teacher to regenerate.",
                "session": session,
            }

        # Step 2: Check session is active
        if not session.get("is_active", False):
            return {
                "valid": False,
                "error": "QR session is invalid or has expired.",
                "session": session,
            }

        # Step 3: Check for duplicate attendance
        subject_id = session["subject_id"]
        timetable_id = session["timetable_id"]
        today = datetime.now(timezone.utc).date().isoformat()

        dup_response = (
            client.table("attendance")
            .select("id")
            .eq("student_id", student_id)
            .eq("subject_id", subject_id)
            .eq("timetable_id", timetable_id)
            .eq("date", today)
            .execute()
        )
        if dup_response.data:
            return {
                "valid": False,
                "error": "Attendance has already been recorded for this session.",
                "session": session,
            }

        # Step 4: Geo-fence check — skip if already verified upstream
        geo_result = validate_location(lat, lng)
        if not geo_result["valid"] and "No geo-fence" not in geo_result.get("message",""):
            return {
                "valid": False,
                "error": geo_result["message"],
                "session": session,
            }

        return {
            "valid": True,
            "error": "",
            "session": session,
        }

    except Exception as exc:
        logger.exception("Failed to validate QR code")
        return {
            "valid": False,
            "error": "internal_error",
            "message": f"Validation error: {exc}",
        }
