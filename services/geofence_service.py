"""
Geo-fencing service.

Validates a student's GPS coordinates against active campus geo-fence records
stored in the Supabase `geo_fence` table.
"""
import logging
from dataclasses import dataclass
from typing import Optional

from geopy.distance import geodesic

from utils.supabase_client import get_client, get_service_client

logger = logging.getLogger(__name__)


@dataclass
class GeoFenceResult:
    valid: bool
    campus_name: Optional[str] = None
    distance_from_center: Optional[float] = None
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "valid": self.valid,
            "campus_name": self.campus_name,
            "distance_from_center": self.distance_from_center,
            "message": self.message,
        }


def compute_distance(point_a: tuple, point_b: tuple) -> float:
    """Return the geodesic distance in meters between two (lat, lng) points.

    Pure function — no side effects, no DB access.

    Args:
        point_a: (latitude, longitude) of the first point.
        point_b: (latitude, longitude) of the second point.

    Returns:
        Distance in meters as a float.
    """
    return geodesic(point_a, point_b).meters


def validate_location(lat: float, lng: float) -> dict:
    """Validate a student's GPS coordinates against active geo-fence records.

    Fetches all active rows from the `geo_fence` table, computes the geodesic
    distance from the student's position to each fence centre, and returns a
    GeoFenceResult dict.

    Algorithm:
        1. If no active fences exist → valid=True with skip message.
        2. For each fence, if distance ≤ radius → valid=True with campus info.
        3. If no fence matches → valid=False with distance to nearest fence and
           a human-readable message.

    Args:
        lat: Student's latitude.
        lng: Student's longitude.

    Returns:
        dict with keys: valid (bool), campus_name (str|None),
        distance_from_center (float|None), message (str).
    """
    try:
        client = get_service_client()
        response = (
            client.table("geo_fence")
            .select("id, name, center_latitude, center_longitude, radius_meters")
            .eq("is_active", True)
            .execute()
        )
        fences = response.data or []
    except Exception:
        logger.exception("Failed to fetch geo_fence records from database")
        return GeoFenceResult(
            valid=False,
            message="Unable to verify location. Please try again.",
        ).to_dict()

    # No fences configured — skip check
    if not fences:
        return GeoFenceResult(
            valid=True,
            message="No geo-fence configured. Skipping check.",
        ).to_dict()

    student_pos = (lat, lng)
    nearest_distance: Optional[float] = None
    nearest_campus: Optional[str] = None

    for fence in fences:
        fence_center = (fence["center_latitude"], fence["center_longitude"])
        distance = compute_distance(fence_center, student_pos)

        # Track nearest fence for the "outside all fences" case
        if nearest_distance is None or distance < nearest_distance:
            nearest_distance = distance
            nearest_campus = fence["name"]

        if distance <= fence["radius_meters"]:
            return GeoFenceResult(
                valid=True,
                campus_name=fence["name"],
                distance_from_center=round(distance, 2),
                message=f"Location verified. You are on {fence['name']} campus.",
            ).to_dict()

    # Student is outside every active fence
    nearest_distance_rounded = round(nearest_distance, 2)
    return GeoFenceResult(
        valid=False,
        campus_name=nearest_campus,
        distance_from_center=nearest_distance_rounded,
        message=(
            f"You are {nearest_distance_rounded}m away from campus. "
            "Attendance can only be marked on campus."
        ),
    ).to_dict()
