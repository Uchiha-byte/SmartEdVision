"""
Attendance page for SmartEdVision.

Allows students to mark attendance via face recognition or QR code scan.
Shows attendance history and statistics below the tabs.

Requirements: 3.1, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 4.4, 4.5, 4.6, 4.7,
              5.5, 5.6, 15.2, 15.3
"""
import base64
import json

import streamlit as st

from utils.helpers import require_auth, require_role
from services import face_recognition_service, geofence_service, attendance_service, qr_service

require_auth()
require_role("student")

st.title("Mark Attendance")

# ---------------------------------------------------------------------------
# GPS coordinate inputs — shared across both tabs via session_state
# ---------------------------------------------------------------------------
st.info(
    "Enter your GPS coordinates below. These are used to verify you are on campus. "
    "If your device supports it, you can copy coordinates from your maps app."
)

col_lat, col_lng = st.columns(2)
with col_lat:
    lat = st.number_input(
        "Latitude",
        value=st.session_state.get("gps_lat", 0.0),
        format="%.6f",
        key="gps_lat",
    )
with col_lng:
    lng = st.number_input(
        "Longitude",
        value=st.session_state.get("gps_lng", 0.0),
        format="%.6f",
        key="gps_lng",
    )

gps_unavailable = lat == 0.0 and lng == 0.0

if gps_unavailable:
    st.error(
        "GPS coordinates are not available (both lat and lng are 0.0). "
        "Please enter your coordinates manually to mark attendance."
    )

st.divider()

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_face, tab_qr = st.tabs(["Face Recognition", "QR Code"])

# ── Face Recognition tab ────────────────────────────────────────────────────
with tab_face:
    st.subheader("Face Recognition Attendance")
    st.write("Position your face clearly in the camera frame and capture a photo.")

    photo = st.camera_input("Capture your face", key="face_camera")

    if photo is not None:
        if gps_unavailable:
            st.error(
                "Cannot mark attendance: GPS coordinates are unavailable. "
                "Please enter your latitude and longitude above."
            )
        else:
            with st.spinner("Recognising face… (up to 10 seconds)"):
                # Encode image to base64
                image_bytes = photo.getvalue()
                b64_image = base64.b64encode(image_bytes).decode("utf-8")

                # recognize_face already has a 10-second timeout built in
                recognition_result = face_recognition_service.recognize_face(b64_image)

            if not recognition_result.get("match"):
                error_msg = recognition_result.get("error") or "Face not recognised."
                st.error(error_msg)
            else:
                matched_user_id = recognition_result.get("user_id")
                confidence = recognition_result.get("confidence", 0.0)
                authenticated_user_id = st.session_state.get("user_id")

                # Proxy attendance check
                if matched_user_id != authenticated_user_id:
                    st.warning(
                        "⚠️ The recognised face does not match your account. "
                        "Proxy attendance is not allowed."
                    )
                else:
                    # Geo-fence validation
                    with st.spinner("Verifying location…"):
                        geo_result = geofence_service.validate_location(lat, lng)

                    if not geo_result.get("valid"):
                        st.error(geo_result.get("message", "Location validation failed."))
                    else:
                        campus_name = geo_result.get("campus_name") or "campus"

                        # Mark attendance — subject_id and timetable_id are
                        # not yet selectable on this page; use placeholder
                        # values of 0 so the service call is exercised.
                        # In a full deployment these would come from the
                        # student's current timetable slot.
                        with st.spinner("Recording attendance…"):
                            mark_result = attendance_service.mark_attendance(
                                student_id=authenticated_user_id,
                                subject_id=st.session_state.get("current_subject_id", 0),
                                timetable_id=st.session_state.get("current_timetable_id", 0),
                                method="face",
                                confidence_score=confidence,
                                lat=lat,
                                lng=lng,
                            )

                        if mark_result.get("success"):
                            st.success(
                                f"✅ Attendance marked! "
                                f"Confidence: {confidence:.1f}% | "
                                f"Campus: {campus_name}"
                            )
                        else:
                            st.error(
                                mark_result.get("message", "Failed to record attendance.")
                            )

# ── QR Code tab ─────────────────────────────────────────────────────────────
with tab_qr:
    st.subheader("QR Code Attendance")
    st.write(
        "Ask your teacher to display the QR code on their screen. "
        "Copy the QR data (JSON string) and paste it below, then click **Submit**."
    )
    st.caption(
        "Tip: If you have a QR scanner app, scan the code and copy the raw text it shows."
    )

    qr_raw = st.text_area(
        "Paste QR code data (JSON)",
        placeholder='{"session_id": "...", "subject_id": 1, "token": "..."}',
        height=120,
        key="qr_raw_input",
    )

    if st.button("Submit QR Attendance", key="qr_submit"):
        if not qr_raw.strip():
            st.error("Please paste the QR code data before submitting.")
        elif gps_unavailable:
            st.error(
                "Cannot mark attendance: GPS coordinates are unavailable. "
                "Please enter your latitude and longitude above."
            )
        else:
            # Decode JSON
            try:
                qr_data = json.loads(qr_raw.strip())
            except json.JSONDecodeError as exc:
                st.error(f"Invalid QR data — could not parse JSON: {exc}")
                qr_data = None

            if qr_data is not None:
                student_id = st.session_state.get("user_id")

                with st.spinner("Validating QR code…"):
                    validation_result = qr_service.validate_qr(
                        qr_data=qr_data,
                        student_id=student_id,
                        lat=lat,
                        lng=lng,
                    )

                if not validation_result.get("valid"):
                    st.error(
                        validation_result.get("error") or "QR validation failed."
                    )
                else:
                    session = validation_result.get("session", {})
                    subject_id = session.get("subject_id", 0)
                    timetable_id = session.get("timetable_id", 0)

                    with st.spinner("Recording attendance…"):
                        mark_result = attendance_service.mark_attendance(
                            student_id=student_id,
                            subject_id=subject_id,
                            timetable_id=timetable_id,
                            method="qr",
                            lat=lat,
                            lng=lng,
                        )

                    if mark_result.get("success"):
                        st.success("✅ Attendance marked via QR code!")
                    else:
                        st.error(
                            mark_result.get("message", "Failed to record attendance.")
                        )

# ---------------------------------------------------------------------------
# Attendance history — shown below both tabs
# ---------------------------------------------------------------------------
st.divider()
st.subheader("My Attendance History")

user_id = st.session_state.get("user_id")
if user_id:
    with st.spinner("Loading attendance stats…"):
        stats = attendance_service.get_student_stats(user_id)

    if not isinstance(stats, dict) or stats.get("error"):
        st.error(stats.get("message", "Could not load attendance data."))
    else:
        total = stats.get("total", 0)
        present = stats.get("present", 0)
        percentage = stats.get("percentage", 0.0)

        # Overall summary
        col1, col2, col3 = st.columns(3)
        col1.metric("Overall Attendance", f"{percentage:.1f}%")
        col2.metric("Classes Attended", present)
        col3.metric("Total Classes", total)

        if percentage < 75 and total > 0:
            st.warning(
                f"⚠️ Your attendance is {percentage:.1f}%, which is below the 75% requirement."
            )

        # Subject-wise breakdown
        by_subject = stats.get("by_subject", [])
        if by_subject:
            st.write("**Subject-wise Breakdown**")
            table_data = [
                {
                    "Subject": s.get("subject_name", "Unknown"),
                    "Present": s.get("present", 0),
                    "Total": s.get("total", 0),
                    "Percentage (%)": f"{s.get('percentage', 0.0):.1f}",
                }
                for s in by_subject
            ]
            st.dataframe(table_data, use_container_width=True)
        else:
            st.info("No attendance records found yet.")
else:
    st.warning("Could not determine your user ID. Please log in again.")
