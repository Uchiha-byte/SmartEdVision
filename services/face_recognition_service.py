"""
Face recognition service for SmartEdVision.

Provides face enrollment and recognition using the `face_recognition` library.
Encodings are stored in the `faces` table in Supabase as JSONB arrays.
"""
import base64
import concurrent.futures
import logging
from io import BytesIO

import numpy as np
import face_recognition
from PIL import Image

from utils.supabase_client import get_client

logger = logging.getLogger(__name__)

THRESHOLD = 0.6


# ---------------------------------------------------------------------------
# Pure helper functions
# ---------------------------------------------------------------------------

def decode_base64_image(b64: str) -> np.ndarray:
    """Decode a base64-encoded image string to an RGB numpy array.

    Args:
        b64: Base64-encoded image string (with or without data-URI prefix).

    Returns:
        RGB numpy array of shape (H, W, 3).
    """
    # Strip data-URI prefix if present (e.g. "data:image/jpeg;base64,...")
    if "," in b64:
        b64 = b64.split(",", 1)[1]

    image_bytes = base64.b64decode(b64)
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    return np.array(image)


def compute_average_encoding(encodings: list) -> np.ndarray:
    """Compute the element-wise mean of a list of 128-d face encodings.

    Args:
        encodings: Non-empty list of numpy arrays, each of shape (128,).

    Returns:
        A single 128-d numpy array representing the average encoding.
    """
    return np.mean(encodings, axis=0)


# ---------------------------------------------------------------------------
# DB-touching service functions
# ---------------------------------------------------------------------------

def enroll_face(user_id: str, base64_images: list) -> dict:
    """Enroll a student's face by processing multiple images.

    For each image:
      - Decode from base64 to RGB array.
      - Detect faces; skip the image if zero or more than one face is found.
      - Compute the 128-d encoding for the single detected face.

    If at least one valid encoding is collected, compute the average and
    store it in the `faces` table linked to `user_id`.

    Args:
        user_id: UUID string of the student.
        base64_images: List of base64-encoded image strings.

    Returns:
        {"success": bool, "message": str}
    """
    try:
        valid_encodings = []

        for idx, b64 in enumerate(base64_images):
            try:
                rgb_array = decode_base64_image(b64)
            except Exception as exc:
                logger.warning("Image %d could not be decoded: %s", idx, exc)
                continue

            face_locations = face_recognition.face_locations(rgb_array)

            if len(face_locations) == 0:
                logger.info("Image %d: no face detected — skipping.", idx)
                continue
            if len(face_locations) > 1:
                logger.info("Image %d: multiple faces detected — skipping.", idx)
                continue

            encodings = face_recognition.face_encodings(rgb_array, face_locations)
            if encodings:
                valid_encodings.append(encodings[0])

        if not valid_encodings:
            return {
                "success": False,
                "message": (
                    "No valid face found in any of the submitted images. "
                    "Please retake photos in better lighting with only one face visible."
                ),
            }

        average_encoding = compute_average_encoding(valid_encodings)
        encoding_list = average_encoding.tolist()

        client = get_client()
        client.table("faces").insert(
            {"user_id": user_id, "encoding": encoding_list}
        ).execute()

        return {
            "success": True,
            "message": (
                f"Face enrolled successfully using {len(valid_encodings)} "
                f"valid image(s)."
            ),
        }

    except Exception as exc:
        logger.exception("Unexpected error in enroll_face for user %s", user_id)
        return {
            "success": False,
            "message": "Something went wrong during enrollment. Please try again.",
        }


def _recognize_face_impl(base64_image: str) -> dict:
    """Core face recognition logic (called inside a timeout wrapper).

    Steps:
      1. Decode the image and detect faces.
      2. Return an error if zero or more than one face is found.
      3. Load all stored encodings from the `faces` table.
      4. Compute Euclidean distances between the captured encoding and every
         stored encoding.
      5. Apply the 0.6 threshold to determine a match.

    Args:
        base64_image: Base64-encoded image string.

    Returns:
        dict with keys: match (bool), user_id (str), confidence (float),
        distance (float), error (str). Keys are present but may be None
        when not applicable.
    """
    try:
        # --- Decode and detect faces ---
        try:
            rgb_array = decode_base64_image(base64_image)
        except Exception as exc:
            logger.warning("Could not decode recognition image: %s", exc)
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "Could not decode the provided image.",
            }

        face_locations = face_recognition.face_locations(rgb_array)

        if len(face_locations) == 0:
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "No face found in the image. Please try again.",
            }

        if len(face_locations) > 1:
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "Multiple faces detected. Only one student at a time.",
            }

        captured_encodings = face_recognition.face_encodings(rgb_array, face_locations)
        if not captured_encodings:
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "No face found in the image. Please try again.",
            }
        captured_encoding = captured_encodings[0]

        # --- Load stored encodings from DB ---
        client = get_client()
        response = client.table("faces").select("user_id, encoding").execute()
        rows = response.data if response.data else []

        if not rows:
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "No enrolled faces found. Please enroll first.",
            }

        # --- Compute distances ---
        stored_encodings = []
        stored_user_ids = []
        for row in rows:
            stored_encodings.append(np.array(row["encoding"], dtype=np.float64))
            stored_user_ids.append(row["user_id"])

        distances = face_recognition.face_distance(stored_encodings, captured_encoding)
        best_idx = int(np.argmin(distances))
        best_distance = float(distances[best_idx])
        best_user_id = stored_user_ids[best_idx]

        # --- Apply threshold ---
        if best_distance < THRESHOLD:
            confidence = (1.0 - best_distance) * 100.0
            return {
                "match": True,
                "user_id": best_user_id,
                "confidence": confidence,
                "distance": best_distance,
                "error": None,
            }
        else:
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": best_distance,
                "error": (
                    "Face not recognised. Please use the QR backup method."
                ),
            }

    except Exception as exc:
        logger.exception("Unexpected error in _recognize_face_impl")
        return {
            "match": False,
            "user_id": None,
            "confidence": None,
            "distance": None,
            "error": "Something went wrong during face recognition. Please try again.",
        }


def recognize_face(base64_image: str) -> dict:
    """Identify a student from a single captured image with a 10-second timeout.

    Delegates the actual recognition work to :func:`_recognize_face_impl` and
    enforces a 10-second wall-clock limit using
    ``concurrent.futures.ThreadPoolExecutor``.  If the operation does not
    complete within the timeout, a structured timeout error dict is returned
    instead of raising an exception.

    Args:
        base64_image: Base64-encoded image string.

    Returns:
        dict with keys: match (bool), user_id (str|None), confidence
        (float|None), distance (float|None), error (str|None).
    """
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(_recognize_face_impl, base64_image)
        try:
            return future.result(timeout=10)
        except concurrent.futures.TimeoutError:
            logger.warning("recognize_face timed out after 10 seconds")
            return {
                "match": False,
                "user_id": None,
                "confidence": None,
                "distance": None,
                "error": "Face recognition timed out. Please try again.",
            }
