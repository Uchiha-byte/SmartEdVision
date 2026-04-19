"""
SmartEdVision — Unified Dashboard
All features are embedded here, role-gated via sidebar navigation.
"""
import base64
import datetime
import json

import streamlit as st

from utils.helpers import require_auth, require_role, format_time
from utils import ui
from utils.supabase_client import get_client, get_service_client
from services import (
    attendance_service, timetable_service, ai_agent,
    face_recognition_service, geofence_service, qr_service, report_service,
)

require_auth()
require_role("student")

st.set_page_config(page_title="SmartEdVision", page_icon="🎓", layout="wide")
ui.inject_custom_css()

role     = st.session_state.get("role", "student")
user_id  = st.session_state.get("user_id", "")
profile  = st.session_state.get("profile", {}) or {}
name     = profile.get("full_name", "User")
today    = datetime.date.today()
today_str = today.isoformat()
day_name  = today.strftime("%A")
DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday"]

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"### 🎓 SmartEdVision")
    st.caption(f"Logged in as **{name}**")
    st.caption(f"Role: `{role.capitalize()}`")
    st.divider()

    if role == "student":
        SECTIONS = ["🏠 Home", "📋 Mark Attendance", "🤖 AI Tasks", "🗓️ Timetable", "🔔 Notifications"]
    elif role == "teacher":
        SECTIONS = ["🏠 Home", "📷 QR Attendance", "✏️ Manual Attendance",
                    "📋 Attendance Records", "🗓️ Timetable", "📊 Reports",
                    "👥 Upload Students", "🎭 Face Enrollment"]
    else:  # admin
        SECTIONS = ["🏠 Home", "👥 Users", "🗓️ Timetable", "📊 Reports",
                    "📍 Geo-Fence", "🎭 Face Enrollment", "📈 Analytics"]

    section = st.radio("Navigate", SECTIONS, label_visibility="collapsed")
    st.divider()
    if st.button("🚪 Logout", width='stretch'):
        for k in ["token","refresh_token","user_id","role","profile"]:
            st.session_state.pop(k, None)
        st.switch_page("app.py")

# ── Notifications helper ──────────────────────────────────────────────────────
def _show_notifications():
    try:
        sb = get_client()
        notifs = (sb.table("notifications").select("id,title,message,type,created_at")
                  .eq("user_id", user_id).eq("is_read", False)
                  .order("created_at", desc=True).execute()).data or []
    except Exception:
        notifs = []
    count = len(notifs)
    label = f"🔔 Notifications ({count} unread)" if count else "🔔 Notifications (none)"
    with st.expander(label, expanded=False):
        if not notifs:
            st.info("No unread notifications.")
        else:
            icons = {"attendance_warning":"⚠️","recommendation":"🤖"}
            for n in notifs:
                ntype = n.get("type", "")
                ntitle = n.get("title", "")
                st.markdown(f"**{icons.get(ntype, '📢')} {ntitle}**")
                st.write(n.get("message",""))
                st.caption(n.get("created_at","")[:10])
                st.divider()
            if st.button("✅ Mark all read", key="mark_read"):
                try:
                    ids = [n["id"] for n in notifs]
                    get_client().table("notifications").update({"is_read":True}).in_("id",ids).execute()
                    st.rerun()
                except Exception:
                    st.error("Failed to mark as read.")



# =============================================================================
# STUDENT SECTIONS
# =============================================================================

def _student_home():
    st.title(f"Welcome, {name} 👋")
    _show_notifications()
    st.divider()

    # Attendance overview
    stats = attendance_service.get_student_stats(user_id)
    if stats.get("success") is not False:
        pct   = stats.get("percentage", 0.0)
        total = stats.get("total", 0)
        pres  = stats.get("present", 0)
        if pct < 75.0 and total > 0:
            st.warning(f"⚠️ Attendance is **{pct:.1f}%** — below the 75% requirement.")
        c1, c2, c3 = st.columns(3)
        c1.metric("Overall Attendance", f"{pct:.1f}%")
        c2.metric("Classes Attended",   pres)
        c3.metric("Total Classes",      total)
        by_sub = stats.get("by_subject", [])
        if by_sub:
            st.subheader("Subject-wise Attendance")
            st.dataframe([{"Subject": s["subject_name"], "Attended": s["present"],
                           "Total": s["total"], "%": f"{s['percentage']:.1f}"}
                          for s in by_sub], width='stretch', hide_index=True)
    st.divider()

    # Today's schedule — from enrollments
    st.subheader(f"🗓️ Today — {day_name}")
    enrollments = _get_student_enrolled_subjects()
    if not enrollments:
        st.info("Not enrolled in any classes yet.")
    else:
        try:
            today_rows = []
            for enr in enrollments:
                entries = (get_client().table("timetable")
                           .select("start_time,end_time,room_number,subjects(name)")
                           .eq("subject_id", enr["subject_id"])
                           .eq("section", enr["section"])
                           .eq("day", day_name)
                           .order("start_time").execute()).data or []
                for e in entries:
                    si = e.get("subjects") or {}
                    today_rows.append({"Subject": si.get("name","?") if isinstance(si,dict) else "?",
                                       "Section": enr["section"],
                                       "Start":   format_time(e.get("start_time","")),
                                       "End":     format_time(e.get("end_time","")),
                                       "Room":    e.get("room_number","—")})
            today_rows.sort(key=lambda r: r["Start"])
            if today_rows:
                st.dataframe(today_rows, width='stretch', hide_index=True)
            else:
                st.info("No classes today.")
        except Exception:
            st.error("Could not load schedule.")
    st.divider()

    # Pending AI recommendations
    st.subheader("🤖 Pending Recommendations")
    try:
        recs = (get_client().table("recommendations")
                .select("title,description,type,subject,estimated_minutes,priority,reason")
                .eq("student_id", user_id).eq("status","pending").execute()).data or []
        recs.sort(key=lambda r: {"high":0,"medium":1,"low":2}.get(r.get("priority","low"),2))
        if not recs:
            st.info("No pending recommendations. Go to AI Tasks to generate some.")
        for rec in recs:
            p = rec.get("priority","medium")
            icon = {"high":"🔴","medium":"🟡","low":"🟢"}.get(p,"⚪")
            with st.expander(f"{icon} [{p.upper()}] {rec.get('title','')}"):
                st.write(rec.get("description",""))
                c1,c2,c3 = st.columns(3)
                c1.caption(f"Subject: {rec.get('subject','—')}")
                c2.caption(f"Type: {rec.get('type','—')}")
                c3.caption(f"Est: {rec.get('estimated_minutes','—')} min")
    except Exception:
        st.error("Could not load recommendations.")


def _student_attendance():
    st.title("📋 Mark Attendance")

    # ── Step 1: Get location via streamlit-js-eval (browser Geolocation API) ──
    st.subheader("📍 Step 1 — Location Verification")
    st.caption("Your browser will request location permission. This is mandatory to mark attendance.")

    from streamlit_js_eval import get_geolocation
    loc = get_geolocation()   # triggers browser permission popup; returns dict or None

    lat, lng = 0.0, 0.0
    geo_result = {}

    if loc is None:
        st.info("⏳ Waiting for location permission… Allow access in your browser popup.")
        st.stop()

    coords = loc.get("coords", {})
    lat = float(coords.get("latitude",  0.0))
    lng = float(coords.get("longitude", 0.0))

    if lat == 0.0 and lng == 0.0:
        st.error("❌ Could not read coordinates. Please allow location access and refresh.")
        st.stop()

    # Verify against admin-configured geo-fence
    with st.spinner("Verifying campus location…"):
        geo_result = geofence_service.validate_location(lat, lng)

    if geo_result.get("valid"):
        campus = geo_result.get("campus_name", "campus")
        dist   = geo_result.get("distance_from_center", 0) or 0
        st.success(f"✅ Location verified — **{campus}** ({dist:.0f} m from centre)")
    else:
        st.error(f"🚫 {geo_result.get('message', 'You are not on campus.')}")
        st.error("**Attendance cannot be marked outside campus boundaries.**")
        st.stop()   # hard block

    st.divider()

    # ── Step 2: Select class ──────────────────────────────────────────────────
    st.subheader("📚 Step 2 — Select Your Class")
    enrollments = _get_student_enrolled_subjects()
    if not enrollments:
        st.warning("You are not enrolled in any classes. Your teacher needs to enroll you first.")
        return

    slot_labels = {}
    try:
        for enr in enrollments:
            entries = (get_client().table("timetable")
                       .select("id,subject_id,start_time,end_time,room_number,subjects(name)")
                       .eq("subject_id", enr["subject_id"])
                       .eq("section", enr["section"])
                       .eq("day", day_name)
                       .order("start_time").execute()).data or []
            for e in entries:
                si = e.get("subjects") or {}
                sname = si.get("name", "?") if isinstance(si, dict) else "?"
                label = (f"{sname} | Sec {enr['section']} | "
                         f"{format_time(e.get('start_time',''))}-{format_time(e.get('end_time',''))}")
                slot_labels[label] = e
    except Exception:
        pass

    if not slot_labels:
        st.warning("No classes scheduled today for your enrolled subjects.")
        return

    chosen_label = st.selectbox("Select your class", list(slot_labels.keys()))
    chosen_slot  = slot_labels[chosen_label]
    subject_id   = chosen_slot.get("subject_id", 0)
    timetable_id = chosen_slot.get("id", 0)

    st.divider()

    # ── Step 3: Choose attendance method ─────────────────────────────────────
    st.subheader("🎯 Step 3 — Mark Attendance")
    method_choice = st.radio("Choose method", ["📸 Face Recognition", "📱 QR Code"],
                             horizontal=True, key="att_method")

    if method_choice == "📸 Face Recognition":
        st.write("Keep your face centred in the camera. Photos are captured automatically every 2 seconds.")

        # Auto-capture state
        key_photos  = f"att_photos_{user_id}"
        key_running = f"att_running_{user_id}"
        key_done    = f"att_done_{user_id}"
        if key_photos  not in st.session_state: st.session_state[key_photos]  = []
        if key_running not in st.session_state: st.session_state[key_running] = False
        if key_done    not in st.session_state: st.session_state[key_done]    = False

        TARGET = 5  # 5 frames is enough for recognition

        if st.session_state[key_done]:
            st.success("✅ Photos captured. Processing…")
        else:
            col1, col2 = st.columns(2)
            if col1.button("▶️ Start Capture", type="primary",
                           disabled=st.session_state[key_running], key="att_start"):
                st.session_state[key_photos]  = []
                st.session_state[key_running] = True
                st.session_state[key_done]    = False
                st.rerun()
            if col2.button("🔄 Reset", key="att_reset"):
                st.session_state[key_photos]  = []
                st.session_state[key_running] = False
                st.session_state[key_done]    = False
                st.rerun()

            count = len(st.session_state[key_photos])
            st.progress(count / TARGET, text=f"Captured {count}/{TARGET}")

            frame = st.camera_input("Camera", key=f"att_cam_{count}", label_visibility="collapsed")

            if st.session_state[key_running] and frame is not None and count < TARGET:
                st.session_state[key_photos].append(base64.b64encode(frame.getvalue()).decode())
                count = len(st.session_state[key_photos])
                if count < TARGET:
                    st.components.v1.html(
                        "<script>setTimeout(function(){"
                        "window.parent.document.querySelectorAll('iframe')"
                        ".forEach(function(f){try{f.contentWindow.location.reload();}catch(e){}});"
                        "},2000);</script>", height=0)
                    st.rerun()
                else:
                    st.session_state[key_running] = False
                    st.session_state[key_done]    = True
                    st.rerun()

        # Process when done
        if st.session_state[key_done] and st.session_state[key_photos]:
            with st.spinner("Recognising face… (up to 10s)"):
                # Try each captured frame until one matches
                res = {"match": False, "error": "No face found in any captured frame."}
                for b64 in st.session_state[key_photos]:
                    r = face_recognition_service.recognize_face(b64)
                    if r.get("match"):
                        res = r
                        break
                    elif r.get("error") and "No face" not in r.get("error",""):
                        res = r  # keep last meaningful error

            if not res.get("match"):
                st.error(res.get("error", "Face not recognised. Please try again."))
                st.session_state[key_done]   = False
                st.session_state[key_photos] = []
            elif res.get("user_id") != user_id:
                st.warning("⚠️ Face does not match your account. Proxy attendance not allowed.")
                st.session_state[key_done]   = False
                st.session_state[key_photos] = []
            else:
                with st.spinner("Recording…"):
                    mr = attendance_service.mark_attendance(
                        student_id=user_id, subject_id=subject_id,
                        timetable_id=timetable_id, method="face",
                        confidence_score=res.get("confidence"), lat=lat, lng=lng)
                if mr.get("success"):
                    st.success(
                        f"✅ Attendance marked! "
                        f"Confidence: {res.get('confidence', 0):.1f}% | "
                        f"Campus: {geo_result.get('campus_name', 'campus')}")
                    st.balloons()
                    st.session_state[key_done]   = False
                    st.session_state[key_photos] = []
                else:
                    st.error(mr.get("message", "Failed to record."))
                    st.session_state[key_done]   = False
                    st.session_state[key_photos] = []

    else:  # QR Code
        st.write("Point your camera at the QR code. It will be scanned automatically.")

        # Auto-scan state
        key_scanned = f"qr_scanned_{user_id}"
        key_qrdata  = f"qr_data_{user_id}"
        if key_scanned not in st.session_state: st.session_state[key_scanned] = False
        if key_qrdata  not in st.session_state: st.session_state[key_qrdata]  = None

        if not st.session_state[key_scanned]:
            scan_count = st.session_state.get(f"qr_scan_count_{user_id}", 0)
            qr_frame = st.camera_input("Scan QR Code", key=f"qr_cam_{scan_count}",
                                       label_visibility="collapsed")

            if qr_frame:
                try:
                    from pyzbar.pyzbar import decode as pyzbar_decode
                    from PIL import Image as PILImage
                    import io as _io
                    img = PILImage.open(_io.BytesIO(qr_frame.getvalue()))
                    decoded = pyzbar_decode(img)
                    if decoded:
                        raw_text = decoded[0].data.decode("utf-8")
                        try:
                            qr_data = json.loads(raw_text)
                            st.session_state[key_scanned] = True
                            st.session_state[key_qrdata]  = qr_data
                            st.rerun()
                        except json.JSONDecodeError:
                            st.error("QR found but data is invalid. Ask teacher to regenerate.")
                    else:
                        # No QR yet — auto-retry after 1 second
                        st.caption("🔍 Scanning… hold the QR code steady in frame.")
                        st.session_state[f"qr_scan_count_{user_id}"] = scan_count + 1
                        st.components.v1.html(
                            "<script>setTimeout(function(){"
                            "window.parent.document.querySelectorAll('iframe')"
                            ".forEach(function(f){try{f.contentWindow.location.reload();}catch(e){}});"
                            "},1000);</script>", height=0)
                        st.rerun()
                except Exception as e:
                    st.error(f"Scan error: {e}")

        if st.session_state[key_scanned] and st.session_state[key_qrdata]:
            qr_data = st.session_state[key_qrdata]
            st.info(f"✅ QR scanned — Session: `{qr_data.get('session_id','')[:8]}…`")

            # Show what was decoded (helps debug)
            with st.expander("📋 QR data decoded", expanded=False):
                st.json(qr_data)

            with st.spinner("Validating QR…"):
                vr = qr_service.validate_qr(qr_data, user_id, lat, lng)

            if not vr.get("valid"):
                err_msg = vr.get("error", "QR validation failed.")
                st.error(err_msg)
                # Show full response for debugging
                with st.expander("🔍 Debug info"):
                    st.write(vr)
                st.session_state[key_scanned] = False
                st.session_state[key_qrdata]  = None
            else:
                sess = vr.get("session", {})
                with st.spinner("Recording…"):
                    mr = attendance_service.mark_attendance(
                        student_id=user_id,
                        subject_id=sess.get("subject_id", subject_id),
                        timetable_id=sess.get("timetable_id", timetable_id),
                        method="qr", lat=lat, lng=lng)
                if mr.get("success"):
                    st.success("✅ Attendance marked via QR!")
                    st.balloons()
                    st.session_state[key_scanned] = False
                    st.session_state[key_qrdata]  = None
                else:
                    st.error(mr.get("message", "Failed."))
                    with st.expander("🔍 Debug info"):
                        st.write(mr)
                    st.session_state[key_scanned] = False
                    st.session_state[key_qrdata]  = None

    st.divider()
    st.subheader("My Attendance History")
    stats = attendance_service.get_student_stats(user_id)
    if stats.get("success") is not False:
        c1, c2, c3 = st.columns(3)
        c1.metric("Overall %", f"{stats.get('percentage', 0):.1f}%")
        c2.metric("Present",   stats.get("present", 0))
        c3.metric("Total",     stats.get("total", 0))
        by_sub = stats.get("by_subject", [])
        if by_sub:
            st.dataframe(
                [{"Subject": s["subject_name"], "Present": s["present"],
                  "Total": s["total"], "%": f"{s['percentage']:.1f}"}
                 for s in by_sub],
                width='stretch', hide_index=True)

def _student_ai():
    st.title("🤖 AI Tasks")
    user_id_local = user_id

    tab_recs, tab_chat, tab_quiz = st.tabs(["📚 Recommendations", "💬 AI Chat", "📝 Task Quiz"])

    with tab_recs:
        if st.button("✨ Generate Recommendations"):
            with st.spinner("Generating…"):
                result = ai_agent.generate_recommendations(user_id_local)
            if not result.get("has_free_period"):
                st.info("No free periods today — recommendations are generated during free periods.")
            else:
                recs = result.get("recommendations",[])
                st.success(f"Generated {len(recs)} recommendation(s).")
        st.divider()
        try:
            pending = (get_client().table("recommendations")
                       .select("id,title,description,type,subject,estimated_minutes,priority,reason")
                       .eq("student_id", user_id_local).eq("status","pending")
                       .order("generated_at", desc=True).execute()).data or []
            pending.sort(key=lambda r: {"high":0,"medium":1,"low":2}.get(r.get("priority","low"),2))
            if not pending:
                st.info("No pending recommendations.")
            for rec in pending:
                rid = rec.get("id")
                p   = rec.get("priority","medium")
                icon = {"high":"🔴","medium":"🟡","low":"🟢"}.get(p,"⚪")
                with st.expander(f"{icon} [{p.upper()}] {rec.get('title','')}"):
                    st.write(rec.get("description",""))
                    c1,c2,c3,c4 = st.columns(4)
                    c1.caption(f"Type: {rec.get('type','—')}")
                    c2.caption(f"Subject: {rec.get('subject','—')}")
                    c3.caption(f"Duration: {rec.get('estimated_minutes','—')} min")
                    c4.caption(f"Priority: {p}")
                    if rec.get("reason"): st.caption(f"_{rec['reason']}_")
                    b1,b2,_ = st.columns([1,1,4])
                    if b1.button("✅ Complete", key=f"c_{rid}"):
                        get_client().table("recommendations").update(
                            {"status":"completed","completed_at":datetime.datetime.utcnow().isoformat()}
                        ).eq("id",rid).execute()
                        st.rerun()
                    if b2.button("⏭️ Skip", key=f"s_{rid}"):
                        get_client().table("recommendations").update({"status":"skipped"}).eq("id",rid).execute()
                        st.rerun()
        except Exception:
            st.error("Could not load recommendations.")

    with tab_chat:
        st.caption("Ask academic or career questions.")
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = []
        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])
        q = st.chat_input("Ask anything…")
        if q:
            st.session_state["chat_history"].append({"role":"user","content":q})
            with st.chat_message("user"): st.write(q)
            with st.chat_message("assistant"):
                with st.spinner("Thinking…"):
                    resp = ai_agent.chat_with_agent(user_id_local, q)
                ans = resp.get("answer","Sorry, could not process your question.")
                if not resp.get("success"): st.error(ans)
                else: st.write(ans)
                st.session_state["chat_history"].append({"role":"assistant","content":ans})

    with tab_quiz:
        st.subheader("📝 Task Submission & Quiz")
        st.caption("Take a 5-question quiz based on your recently completed tasks to test your learning.")

        if "current_quiz" not in st.session_state:
            st.session_state.current_quiz = None

        if st.session_state.current_quiz is None:
            # Quiz topic selection
            try:
                completed_recs = (get_client().table("recommendations")
                                 .select("id, title, subject, completed_at")
                                 .eq("student_id", user_id_local)
                                 .eq("status", "completed")
                                 .order("completed_at", desc=True)
                                 .limit(10).execute()).data or []

                if not completed_recs:
                    st.info("No completed tasks found. Mark a recommendation as 'Complete' to enable quizzes.")
                else:
                    selected_rec_idx = st.selectbox(
                        "Select a completed task to start your quiz:",
                        range(len(completed_recs)),
                        format_func=lambda x: f"{completed_recs[x]['title']} ({completed_recs[x].get('subject','General')})"
                    )
                    sel_rec = completed_recs[selected_rec_idx]

                    if st.button("🚀 Start Quiz", type="primary"):
                        with st.spinner("AI is generating your quiz..."):
                            quiz_res = ai_agent.generate_task_quiz(user_id_local, sel_rec["id"])
                        if quiz_res.get("success"):
                            st.session_state.current_quiz = {
                                "questions": quiz_res["quiz"],
                                "rec_id": sel_rec["id"],
                                "subject": quiz_res.get("subject", "General"),
                                "title": sel_rec["title"]
                            }
                            st.rerun()
                        else:
                            st.error(quiz_res.get("error", "Failed to generate quiz."))
            except Exception as e:
                st.error(f"Error loading tasks: {e}")
        else:
            # Active Quiz mode
            quiz_data = st.session_state.current_quiz
            questions = quiz_data["questions"]

            st.info(f"📖 Quiz Topic: **{quiz_data['title']}** ({quiz_data['subject']})")

            with st.form("active_quiz_form"):
                responses = []
                for idx, q in enumerate(questions):
                    st.markdown(f"**Q{idx+1}: {q['question']}**")
                    ans = st.radio(f"Options for Q{idx+1}", q["options"], key=f"quiz_q_{idx}", label_visibility="collapsed")
                    responses.append(ans[0] if ans else None) # Get 'A', 'B', 'C', or 'D'

                if st.form_submit_button("Submit Assessment", width='stretch'):
                    score = 0
                    for idx, q in enumerate(questions):
                        if responses[idx] == q["correct_answer"]:
                            score += 1

                    # Save to database (student_scores)
                    try:
                        sb = get_client()
                        # Attempt to resolve subject_id
                        sub_id = None
                        if quiz_data['subject'] and quiz_data['subject'] != 'General':
                            sub_match = sb.table("subjects").select("id").ilike("name", f"%{quiz_data['subject']}%").limit(1).execute().data
                            if sub_match:
                                sub_id = sub_match[0]["id"]

                        score_record = {
                            "student_id": user_id_local,
                            "subject_id": sub_id,
                            "assessment_type": "AI Task Quiz",
                            "score": float(score),
                            "max_score": 5.0,
                            "date": datetime.date.today().isoformat()
                        }
                        # We use upsert to avoid duplicate keys if they take multiple quizzes on same day for same subject
                        sb.table("student_scores").upsert(score_record).execute()

                        st.session_state.last_quiz_result = {
                            "score": score,
                            "total": 5,
                            "title": quiz_data['title'],
                            "timestamp": datetime.datetime.now()
                        }
                        st.session_state.current_quiz = None
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to record score: {e}")

            if st.button("❌ Quit Quiz"):
                st.session_state.current_quiz = None
                st.rerun()

        # Display history/result
        if "last_quiz_result" in st.session_state:
            res = st.session_state.last_quiz_result
            st.divider()
            col_a, col_b = st.columns([2, 1])
            with col_a:
                st.success(f"Final Score: **{res['score']}/5**")
                st.write(f"Task: {res['title']}")
            with col_b:
                st.caption("Submitted At")
                st.write(res['timestamp'].strftime("%I:%M %p"))
                st.write(res['timestamp'].strftime("%d %b %Y"))
            if st.button("Clear Results View"):
                st.session_state.pop("last_quiz_result")
                st.rerun()


def _student_timetable():
    st.title("🗓️ My Timetable")
    sel_day = st.selectbox("Day", DAYS, index=DAYS.index(day_name) if day_name in DAYS else 0)

    # Get enrolled subjects
    enrollments = _get_student_enrolled_subjects()
    if not enrollments:
        st.info("You are not enrolled in any classes yet. Your teacher will enroll you.")
        return

    # Build timetable from enrollments
    try:
        rows = []
        for enr in enrollments:
            entries = (get_client().table("timetable")
                       .select("start_time,end_time,room_number,subjects(name,code)")
                       .eq("subject_id", enr["subject_id"])
                       .eq("section", enr["section"])
                       .eq("day", sel_day)
                       .order("start_time").execute()).data or []
            for e in entries:
                si = e.get("subjects") or {}
                rows.append({"Subject": si.get("name","?") if isinstance(si,dict) else "?",
                             "Section": enr["section"],
                             "Start":   format_time(e.get("start_time","")),
                             "End":     format_time(e.get("end_time","")),
                             "Room":    e.get("room_number","—")})
        rows.sort(key=lambda r: r["Start"])
        if rows:
            st.dataframe(rows, width='stretch', hide_index=True)
        else:
            st.info(f"No classes on {sel_day}.")
    except Exception:
        st.error("Could not load timetable.")

    # Free periods
    delta = DAYS.index(sel_day) - today.weekday()
    sel_date = (today + datetime.timedelta(days=delta)).isoformat()
    free = timetable_service.get_free_periods(user_id, sel_date)
    if free:
        st.subheader("Free Periods")
        st.dataframe([{"Start":f["start"],"End":f["end"],"Duration":"60 min"} for f in free],
                     width='stretch', hide_index=True)


# =============================================================================
# TEACHER SECTIONS
# =============================================================================

def _teacher_home():
    st.title(f"Welcome, {name} 👋")
    _show_notifications()
    st.divider()
    try:
        sb = get_client()
        subjects = (sb.table("subjects").select("id,name,code,department,semester")
                    .eq("teacher_id", user_id).execute()).data or []
        st.subheader("Your Subjects")
        if subjects:
            st.dataframe([{"Name":s["name"],"Code":s["code"],"Dept":s.get("department","—"),
                           "Sem":s.get("semester","—")} for s in subjects],
                         width='stretch', hide_index=True)
        else:
            st.info("No subjects assigned yet.")
        st.divider()
        st.subheader(f"Today's Classes — {day_name}")
        ids = [s["id"] for s in subjects]
        if ids:
            classes = (sb.table("timetable")
                       .select("id,section,start_time,end_time,room_number,subjects(name,code)")
                       .in_("subject_id", ids).eq("day", day_name).order("start_time").execute()).data or []
            if classes:
                rows = []
                for c in classes:
                    si = c.get("subjects") or {}
                    rows.append({"Subject": si.get("name","?") if isinstance(si,dict) else "?",
                                 "Section": c.get("section","—"),
                                 "Start":   format_time(c.get("start_time","")),
                                 "End":     format_time(c.get("end_time","")),
                                 "Room":    c.get("room_number","—")})
                st.dataframe(rows, width='stretch', hide_index=True)
            else:
                st.info("No classes today.")
    except Exception:
        st.error("Could not load teacher data.")


def _teacher_qr():
    st.title("📷 QR Attendance")
    try:
        sb = get_client()
        subjects = (sb.table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")

    if not subjects:
        st.info("No subjects assigned.")
        return

    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
    sel_sub_lbl = st.selectbox("Subject", list(sub_opts.keys()), key="qr_sub")
    sel_sub = sub_opts[sel_sub_lbl]
    sub_id  = sel_sub["id"]

    try:
        slots = (get_client().table("timetable")
                 .select("id,section,start_time,end_time,room_number")
                 .eq("subject_id", sub_id).eq("day", day_name).order("start_time").execute()).data or []
    except Exception:
        slots = []

    if not slots:
        st.info(f"No slots for {sel_sub_lbl} today.")
        return

    slot_opts = {f"{format_time(s['start_time'])}–{format_time(s['end_time'])} | Sec {s['section']} | Rm {s.get('room_number','—')}": s for s in slots}
    sel_slot_lbl = st.selectbox("Timetable Slot", list(slot_opts.keys()), key="qr_slot")
    sel_slot = slot_opts[sel_slot_lbl]
    tt_id    = sel_slot["id"]

    if st.button("🔲 Generate QR", type="primary"):
        with st.spinner("Generating…"):
            res = qr_service.generate_qr(user_id, sub_id, tt_id)
        if res.get("success") is False:
            st.error(res.get("message","Failed."))
        else:
            st.session_state["qr_generated_at"] = datetime.datetime.now()
            st.session_state["qr_image"]        = res.get("qr_image","")
            st.success("QR generated!")

    if st.session_state.get("qr_image") and st.session_state.get("qr_generated_at"):
        try:
            st.image(base64.b64decode(st.session_state["qr_image"]), width=280,
                     caption="Students scan this to mark attendance")
        except Exception:
            pass
        elapsed   = (datetime.datetime.now() - st.session_state["qr_generated_at"]).total_seconds()
        remaining = max(0, int(60 - elapsed))
        if remaining > 0:
            st.info(f"⏱️ Expires in **{remaining}s**")
        else:
            st.warning("⏰ QR expired. Regenerate.")


def _teacher_manual():
    st.title("✏️ Manual Attendance")

    # ── Add new student inline ────────────────────────────────────────────────
    with st.expander("➕ Add a New Student to the System"):
        with st.form("teacher_add_student"):
            ns_name  = st.text_input("Full Name *")
            ns_email = st.text_input("Email *")
            ns_roll  = st.text_input("Roll Number")
            ns_dept  = st.text_input("Department")
            ns_sec   = st.text_input("Section")
            ns_sem   = st.number_input("Semester", min_value=1, max_value=12, value=None, step=1)
            ns_sub   = st.form_submit_button("Create Student Account")
        if ns_sub:
            if not ns_name.strip() or not ns_email.strip():
                st.error("Name and email are required.")
            else:
                try:
                    import secrets
                    sb = get_service_client()
                    existing = (sb.table("profiles").select("id").eq("email", ns_email.strip()).execute()).data
                    if existing:
                        st.warning("A student with this email already exists.")
                    else:
                        tmp_pass = secrets.token_urlsafe(12)
                        auth_resp = sb.auth.admin.create_user({
                            "email": ns_email.strip(), "password": tmp_pass,
                            "user_metadata": {"full_name": ns_name.strip(), "role": "student"},
                            "email_confirm": True
                        })
                        uid = auth_resp.user.id
                        prof = {"id": uid, "full_name": ns_name.strip(),
                                "email": ns_email.strip(), "role": "student"}
                        if ns_roll.strip(): prof["roll_number"] = ns_roll.strip()
                        if ns_dept.strip(): prof["department"]  = ns_dept.strip()
                        if ns_sec.strip():  prof["section"]     = ns_sec.strip()
                        if ns_sem:          prof["semester"]    = int(ns_sem)
                        sb.table("profiles").insert(prof).execute()
                        st.success(f"Student '{ns_name}' created. Temporary password: `{tmp_pass}`")
                        st.caption("Share this password with the student — they should change it on first login.")
                except Exception as e:
                    st.error(f"Failed: {e}")

    st.divider()
    try:
        subjects = (get_client().table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")

    if not subjects:
        st.info("No subjects assigned.")
        return

    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
    sel_sub_lbl = st.selectbox("Subject", list(sub_opts.keys()), key="man_sub")
    sel_sub = sub_opts[sel_sub_lbl]
    sub_id  = sel_sub["id"]

    try:
        slots = (get_client().table("timetable")
                 .select("id,section,start_time,end_time")
                 .eq("subject_id", sub_id).eq("day", day_name).order("start_time").execute()).data or []
    except Exception:
        slots = []

    if not slots:
        st.info(f"No slots today for {sel_sub_lbl}.")
        return

    slot_opts = {f"{format_time(s['start_time'])}–{format_time(s['end_time'])} | Sec {s['section']}": s for s in slots}
    sel_slot_lbl = st.selectbox("Slot", list(slot_opts.keys()), key="man_slot")
    sel_slot = slot_opts[sel_slot_lbl]
    tt_id    = sel_slot["id"]
    section  = sel_slot["section"]

    # Load only students enrolled in this subject+section
    try:
        enrolled = (get_service_client().table("class_enrollments")
                    .select("student_id, profiles(id,full_name,roll_number,email)")
                    .eq("subject_id", sub_id).eq("section", section).execute()).data or []
        students = []
        for e in enrolled:
            p = e.get("profiles") or {}
            if isinstance(p, dict) and p.get("id"):
                students.append(p)
    except Exception:
        students = []

    if not students:
        st.warning(f"No students enrolled in {sel_sub['name']} Section {section}. "
                   "Upload students via 'Upload Students' first.")
        return

    stu_opts = {f"{s.get('roll_number','—')} | {s['full_name']}": s for s in students}
    sel_stu_lbl = st.selectbox(f"Student ({len(students)} in this class)", list(stu_opts.keys()), key="man_stu")
    sel_stu = stu_opts[sel_stu_lbl]

    status = st.selectbox("Status", ["Present","Absent","Late"], key="man_status")

    if st.button("✅ Mark Attendance", type="primary"):
        with st.spinner("Recording…"):
            mr = attendance_service.mark_attendance(
                student_id=sel_stu["id"], subject_id=sub_id,
                timetable_id=tt_id, method="manual")
        if mr.get("success"):
            st.success(f"Marked **{status}** for **{sel_stu['full_name']}**.")
        elif mr.get("error") == "already_marked":
            st.warning(mr.get("message","Already marked."))
        else:
            st.error(mr.get("message","Failed."))


def _teacher_records():
    st.title("📋 Attendance Records")
    try:
        sb = get_client()
        subjects = (sb.table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")
        return

    if not subjects:
        st.info("No subjects assigned.")
        return

    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
    sel_lbl = st.selectbox("Subject", list(sub_opts.keys()), key="rec_sub")
    sel_sub = sub_opts[sel_lbl]
    date_sel = st.date_input("Date", value=today, key="rec_date")

    records = attendance_service.get_class_attendance(sel_sub["id"], date_sel.isoformat())
    if records and isinstance(records[0], dict) and "error" in records[0]:
        st.error("Could not load records.")
    elif not records:
        st.info("No records for this date.")
    else:
        st.dataframe([{"Name":r.get("student_name","—"),"Status":r.get("status","—"),
                       "Method":r.get("method","—"),
                       "Confidence":f"{r.get('confidence_score',0):.1f}%" if r.get("confidence_score") else "—",
                       "Time":str(r.get("marked_at",""))[:16]}
                      for r in records], width='stretch', hide_index=True)
        present = sum(1 for r in records if r.get("status")=="Present")
        st.caption(f"Present: {present}/{len(records)} ({present/len(records)*100:.1f}%)")


def _get_student_enrolled_subjects():
    """Return list of (subject_id, section) the student is enrolled in."""
    try:
        rows = (get_service_client().table("class_enrollments")
                .select("subject_id,section")
                .eq("student_id", user_id).execute()).data or []
        return rows
    except Exception:
        return []


def _insert_timetable_entry(sub_id, section, day_sel, t_start, t_end, room):
    """Insert one timetable row with overlap check. Returns (ok, message)."""
    existing = (get_client().table("timetable")
                .select("start_time,end_time")
                .eq("section", section).eq("day", day_sel).execute()).data or []
    ts = t_start if isinstance(t_start, str) else t_start.strftime("%H:%M:%S")
    te = t_end   if isinstance(t_end,   str) else t_end.strftime("%H:%M:%S")
    overlap = any(
        not (te <= e["start_time"] or ts >= e["end_time"])
        for e in existing
    )
    if overlap:
        return False, f"Overlap on {day_sel} {ts}-{te} for section {section}"
    get_client().table("timetable").insert({
        "subject_id": sub_id, "section": section,
        "day": day_sel, "start_time": ts, "end_time": te,
        "room_number": room
    }).execute()
    return True, "ok"


def _notify_section_students(subject_id, section, subject_name, teacher_name):
    """Send a notification to all students enrolled in subject+section."""
    try:
        enrolled = (get_service_client().table("class_enrollments")
                    .select("student_id")
                    .eq("subject_id", subject_id).eq("section", section).execute()).data or []
        if not enrolled:
            return
        notifs = [{"user_id": e["student_id"], "title": "Timetable Updated",
                   "message": f"Your timetable for {subject_name} (Section {section}) has been updated by {teacher_name}.",
                   "type": "system", "is_read": False}
                  for e in enrolled]
        get_client().table("notifications").insert(notifs).execute()
    except Exception:
        pass


def _teacher_timetable():
    st.title("🗓️ Timetable Management")
    try:
        subjects = (get_client().table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []

    tab_view, tab_add, tab_excel = st.tabs(["View Schedule", "Add Entry", "Upload Excel"])

    with tab_view:
        sel_day = st.selectbox("Day", DAYS, index=DAYS.index(day_name) if day_name in DAYS else 0, key="tt_day")
        try:
            ids = [s["id"] for s in subjects]
            if ids:
                entries = (get_client().table("timetable")
                           .select("id,section,start_time,end_time,room_number,subjects(name,code)")
                           .in_("subject_id", ids).eq("day", sel_day).order("start_time").execute()).data or []
                if entries:
                    rows = []
                    for e in entries:
                        si = e.get("subjects") or {}
                        rows.append({"Subject": si.get("name","?") if isinstance(si,dict) else "?",
                                     "Section": e.get("section","—"),
                                     "Start":   str(e.get("start_time",""))[:5],
                                     "End":     str(e.get("end_time",""))[:5],
                                     "Room":    e.get("room_number","—")})
                    st.dataframe(rows, width='stretch', hide_index=True)
                else:
                    st.info(f"No classes on {sel_day}.")
        except Exception:
            st.error("Could not load timetable.")

    with tab_add:
        if not subjects:
            st.info("No subjects assigned to you.")
            return
        sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
        with st.form("tt_add"):
            sel_sub_lbl = st.selectbox("Subject", list(sub_opts.keys()))
            section     = st.text_input("Section", placeholder="e.g. A")
            day_sel     = st.selectbox("Day", DAYS)
            c1, c2      = st.columns(2)
            t_start     = c1.time_input("Start", value=datetime.time(9,0))
            t_end       = c2.time_input("End",   value=datetime.time(10,0))
            room        = st.text_input("Room", placeholder="e.g. 101")
            submitted   = st.form_submit_button("Add Entry")
        if submitted:
            if not section.strip() or not room.strip():
                st.error("Section and room are required.")
            elif t_start >= t_end:
                st.error("Start must be before end.")
            else:
                sel_sub = sub_opts[sel_sub_lbl]
                try:
                    ok, msg = _insert_timetable_entry(
                        sel_sub["id"], section.strip(), day_sel, t_start, t_end, room.strip())
                    if ok:
                        _notify_section_students(sel_sub["id"], section.strip(),
                                                 sel_sub["name"], profile.get("full_name","Teacher"))
                        st.success("Timetable entry added and students notified.")
                    else:
                        st.error(msg)
                except Exception as e:
                    st.error(f"Error: {e}")

    with tab_excel:
        st.subheader("Upload Timetable via Excel")
        st.info(
            "Excel columns required: **subject_code**, **section**, **day**, "
            "**start_time** (HH:MM), **end_time** (HH:MM), **room**\n\n"
            "Day must be one of: Monday, Tuesday, Wednesday, Thursday, Friday"
        )
        # Download template
        try:
            import openpyxl, io
            tmpl_wb = openpyxl.Workbook()
            tmpl_ws = tmpl_wb.active
            tmpl_ws.append(["subject_code","section","day","start_time","end_time","room"])
            tmpl_ws.append(["CS301","A","Monday","09:00","10:00","101"])
            buf = io.BytesIO()
            tmpl_wb.save(buf)
            st.download_button("⬇️ Download Template", buf.getvalue(),
                               "timetable_template.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except Exception:
            pass

        uploaded = st.file_uploader("Upload timetable .xlsx", type=["xlsx"], key="tt_excel_upload")
        if uploaded:
            try:
                import openpyxl, io
                wb = openpyxl.load_workbook(io.BytesIO(uploaded.read()))
                ws = wb.active
                hdrs = [str(c.value).strip().lower() if c.value else ""
                        for c in next(ws.iter_rows(min_row=1, max_row=1))]
                required_cols = {"subject_code","section","day","start_time","end_time","room"}
                if not required_cols.issubset(set(hdrs)):
                    st.error(f"Missing columns. Need: {required_cols}. Found: {set(hdrs)}")
                else:
                    # Build subject code → id map for this teacher's subjects
                    sub_code_map = {s["code"].upper(): s for s in subjects}
                    preview_rows = []
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        d = {hdrs[i]: (str(v).strip() if v is not None else "") for i,v in enumerate(row)}
                        if not d.get("subject_code"): continue
                        preview_rows.append(d)

                    st.write(f"Found **{len(preview_rows)}** rows. Preview:")
                    st.dataframe(preview_rows[:5], width='stretch')

                    if st.button("Import Timetable", type="primary", key="tt_import_btn"):
                        ok_count, fail_msgs = 0, []
                        notified_pairs = set()
                        for d in preview_rows:
                            code = d.get("subject_code","").upper()
                            if code not in sub_code_map:
                                fail_msgs.append(f"Subject code '{code}' not assigned to you — skipped.")
                                continue
                            sub = sub_code_map[code]
                            day_val = d.get("day","").capitalize()
                            if day_val not in DAYS:
                                fail_msgs.append(f"Invalid day '{day_val}' — skipped.")
                                continue
                            # Normalise times to HH:MM:SS
                            def _norm_time(t):
                                t = str(t).strip()
                                if len(t) == 5: t += ":00"
                                return t
                            ts = _norm_time(d.get("start_time",""))
                            te = _norm_time(d.get("end_time",""))
                            section_val = d.get("section","").strip()
                            room_val    = d.get("room","").strip()
                            try:
                                success, msg = _insert_timetable_entry(
                                    sub["id"], section_val, day_val, ts, te, room_val)
                                if success:
                                    ok_count += 1
                                    pair = (sub["id"], section_val)
                                    if pair not in notified_pairs:
                                        _notify_section_students(
                                            sub["id"], section_val, sub["name"],
                                            profile.get("full_name","Teacher"))
                                        notified_pairs.add(pair)
                                else:
                                    fail_msgs.append(msg)
                            except Exception as ex:
                                fail_msgs.append(f"Row error: {ex}")

                        st.success(f"Imported {ok_count} timetable entries.")
                        if fail_msgs:
                            with st.expander(f"⚠️ {len(fail_msgs)} issue(s)"):
                                for m in fail_msgs:
                                    st.caption(m)
            except Exception as e:
                st.error(f"Error reading file: {e}")


def _teacher_reports():
    st.title("📊 Attendance Reports")
    try:
        subjects = (get_client().table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")
        return
    if not subjects:
        st.info("No subjects assigned.")
        return
    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
    sel_lbl  = st.selectbox("Subject", list(sub_opts.keys()), key="rpt_sub")
    sel_sub  = sub_opts[sel_lbl]
    c1, c2   = st.columns(2)
    from_d   = c1.date_input("From", value=today - datetime.timedelta(days=30), key="rpt_from")
    to_d     = c2.date_input("To",   value=today, key="rpt_to")
    if from_d > to_d:
        st.error("From must be before To.")
        return
    col_pdf, col_xl = st.columns(2)
    with col_pdf:
        if st.button("Generate PDF"):
            try:
                data = report_service.generate_pdf_report(sel_sub["id"], from_d.isoformat(), to_d.isoformat())
                fname = report_service.get_report_filename(sel_sub["code"], from_d.isoformat(), to_d.isoformat(), "pdf")
                st.download_button("⬇️ Download PDF", data, fname, "application/pdf")
            except ValueError as e:
                st.warning(str(e))
            except Exception:
                st.error("Failed to generate PDF.")
    with col_xl:
        if st.button("Generate Excel"):
            try:
                data = report_service.generate_excel_report(sel_sub["id"], from_d.isoformat(), to_d.isoformat())
                fname = report_service.get_report_filename(sel_sub["code"], from_d.isoformat(), to_d.isoformat(), "xlsx")
                st.download_button("⬇️ Download Excel", data, fname,
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            except ValueError as e:
                st.warning(str(e))
            except Exception:
                st.error("Failed to generate Excel.")


def _teacher_upload_students():
    st.title("👥 Manage Students")

    # Load teacher subjects for enrollment
    try:
        subjects = (get_client().table("subjects").select("id,name,code")
                    .eq("teacher_id", user_id).execute()).data or []
    except Exception:
        subjects = []

    if not subjects:
        st.warning("You have no subjects assigned. Ask an admin to assign subjects first.")
        return

    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}

    tab_excel, tab_existing, tab_manual = st.tabs(["📥 Upload via Excel", "🔍 Enroll Existing Student", "➕ Add New Student"])

    # ── Excel upload ──────────────────────────────────────────────────────────
    with tab_excel:
        st.info(
            "Upload an Excel file to import students and enroll them in a subject/section.\n\n"
            "Required columns: **roll_number**, **full_name**, **email**\n\n"
            "Optional: department, section, semester"
        )
        sel_sub_lbl = st.selectbox("Enroll into subject", list(sub_opts.keys()), key="upload_sub")
        sel_sub = sub_opts[sel_sub_lbl]
        enroll_section = st.text_input("Section for this batch", placeholder="e.g. A", key="upload_section")

        try:
            import openpyxl, io
            tmpl_wb = openpyxl.Workbook(); tmpl_ws = tmpl_wb.active
            tmpl_ws.append(["roll_number","full_name","email","department","section","semester"])
            tmpl_ws.append(["CS2021001","Jane Doe","jane@example.com","Computer Science","A","4"])
            buf = io.BytesIO(); tmpl_wb.save(buf)
            st.download_button("⬇️ Download Template", buf.getvalue(),
                               "students_template.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except Exception:
            pass

        uploaded = st.file_uploader("Choose .xlsx file", type=["xlsx"], key="stu_upload")
        if uploaded:
            try:
                import openpyxl, io
                wb = openpyxl.load_workbook(io.BytesIO(uploaded.read())); ws = wb.active
                headers = [str(c.value).strip().lower() if c.value else ""
                           for c in next(ws.iter_rows(min_row=1, max_row=1))]
                required = {"roll_number","full_name","email"}
                if not required.issubset(set(headers)):
                    st.error(f"Missing columns. Required: {required}. Found: {set(headers)}")
                else:
                    rows = []
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        d = {headers[i]: (str(v).strip() if v is not None else "") for i,v in enumerate(row)}
                        if d.get("full_name") and d.get("email"):
                            rows.append(d)
                    st.write(f"Found **{len(rows)}** student rows. Preview:")
                    st.dataframe(rows[:5], width='stretch')

                    if st.button("Import & Enroll Students", type="primary", key="import_stu_btn"):
                        if not enroll_section.strip():
                            st.error("Please enter a section before importing.")
                        else:
                            sb = get_service_client()
                            ok, skipped, enrolled_count = 0, 0, 0
                            import secrets
                            for r in rows:
                                try:
                                    existing = (sb.table("profiles").select("id,full_name")
                                                .eq("email", r["email"]).execute()).data
                                    if existing:
                                        uid = existing[0]["id"]
                                        skipped += 1
                                    else:
                                        tmp_pass = secrets.token_urlsafe(12)
                                        auth_resp = sb.auth.admin.create_user({
                                            "email": r["email"], "password": tmp_pass,
                                            "user_metadata": {"full_name": r["full_name"], "role": "student"},
                                            "email_confirm": True
                                        })
                                        uid = auth_resp.user.id if auth_resp.user else None
                                        if not uid: continue
                                        row_section = r.get("section","").strip() or enroll_section.strip()
                                        prof = {"id": uid, "full_name": r["full_name"],
                                                "email": r["email"], "role": "student",
                                                "roll_number": r.get("roll_number",""),
                                                "department":  r.get("department",""),
                                                "section":     row_section,
                                                "semester":    int(r["semester"]) if r.get("semester","").isdigit() else None}
                                        sb.table("profiles").insert(
                                            {k:v for k,v in prof.items() if v is not None and v != ""}
                                        ).execute()
                                        ok += 1
                                    try:
                                        sb.table("class_enrollments").insert({
                                            "student_id": uid, "subject_id": sel_sub["id"],
                                            "section": enroll_section.strip(), "enrolled_by": user_id
                                        }).execute()
                                        enrolled_count += 1
                                        sb.table("notifications").insert({
                                            "user_id": uid, "title": "You have been enrolled in a class",
                                            "message": (f"You have been enrolled in {sel_sub['name']} "
                                                        f"— Section {enroll_section.strip()} by your teacher. "
                                                        f"Check your timetable."),
                                            "type": "system", "is_read": False
                                        }).execute()
                                    except Exception:
                                        pass
                                except Exception:
                                    pass
                            st.success(
                                f"Done! {ok} new accounts created, {skipped} existing. "
                                f"{enrolled_count} students enrolled in "
                                f"{sel_sub['name']} Section {enroll_section.strip()}."
                            )
            except Exception as e:
                st.error(f"Error reading file: {e}")

    # ── Enroll existing student ───────────────────────────────────────────────
    with tab_existing:
        st.info("Search for a student already in the system and enroll them into your class.")

        sel_sub_e_lbl = st.selectbox("Subject", list(sub_opts.keys()), key="exist_sub")
        sel_sub_e     = sub_opts[sel_sub_e_lbl]
        enroll_sec_e  = st.text_input("Section", placeholder="e.g. A", key="exist_sec")

        # Search box
        search_q = st.text_input("Search student by name, email, or roll number", key="exist_search")

        try:
            all_students = (get_service_client().table("profiles")
                            .select("id,full_name,roll_number,email,department,section,semester")
                            .eq("role", "student").order("full_name").execute()).data or []
        except Exception:
            all_students = []
            st.error("Could not load student list.")

        # Filter by search query
        if search_q.strip():
            q = search_q.strip().lower()
            filtered = [s for s in all_students
                        if q in (s.get("full_name","")).lower()
                        or q in (s.get("email","")).lower()
                        or q in (s.get("roll_number","")).lower()]
        else:
            filtered = all_students

        if not filtered:
            st.info("No students found. Try a different search term.")
        else:
            # Show table of results
            st.write(f"**{len(filtered)} student(s) found:**")
            st.dataframe(
                [{"Roll": s.get("roll_number","—"), "Name": s["full_name"],
                  "Email": s.get("email",""), "Dept": s.get("department","—"),
                  "Section": s.get("section","—")}
                 for s in filtered],
                width='stretch', hide_index=True
            )

            # Selectbox to pick one
            stu_opts_e = {
                f"{s.get('roll_number','—')} | {s['full_name']} ({s.get('email','')})": s
                for s in filtered
            }
            sel_stu_e_lbl = st.selectbox("Select student to enroll", list(stu_opts_e.keys()), key="exist_stu_sel")
            sel_stu_e = stu_opts_e[sel_stu_e_lbl]

            if st.button("Enroll in Class", type="primary", key="exist_enroll_btn"):
                if not enroll_sec_e.strip():
                    st.error("Please enter a section.")
                else:
                    try:
                        get_service_client().table("class_enrollments").insert({
                            "student_id": sel_stu_e["id"],
                            "subject_id": sel_sub_e["id"],
                            "section":    enroll_sec_e.strip(),
                            "enrolled_by": user_id
                        }).execute()
                        # Notify the student
                        get_service_client().table("notifications").insert({
                            "user_id": sel_stu_e["id"],
                            "title":   "You have been enrolled in a class",
                            "message": (f"You have been enrolled in {sel_sub_e['name']} "
                                        f"— Section {enroll_sec_e.strip()} by your teacher. "
                                        f"Check your timetable."),
                            "type": "system", "is_read": False
                        }).execute()
                        st.success(
                            f"✅ **{sel_stu_e['full_name']}** enrolled in "
                            f"**{sel_sub_e['name']}** Section **{enroll_sec_e.strip()}**."
                        )
                    except Exception as e:
                        err = str(e)
                        if "duplicate" in err.lower() or "unique" in err.lower():
                            st.warning("This student is already enrolled in this subject/section.")
                        else:
                            st.error(f"Failed: {e}")

    # ── Manual add ────────────────────────────────────────────────────────────
    with tab_manual:
        st.info("Create a single student account and optionally enroll them in a subject/section.")
        sel_sub_m_lbl = st.selectbox("Enroll into subject (optional)", ["(skip)"] + list(sub_opts.keys()), key="man_add_sub")
        enroll_sec_m  = st.text_input("Section", placeholder="e.g. A", key="man_add_sec")

        with st.form("teacher_manual_add_student"):
            m_name  = st.text_input("Full Name *")
            m_email = st.text_input("Email *")
            m_roll  = st.text_input("Roll Number")
            m_dept  = st.text_input("Department")
            m_sem   = st.number_input("Semester", min_value=1, max_value=12, value=None, step=1)
            m_sub   = st.form_submit_button("Create Student")

        if m_sub:
            if not m_name.strip() or not m_email.strip():
                st.error("Name and email are required.")
            else:
                try:
                    import secrets
                    sb = get_service_client()
                    existing = (sb.table("profiles").select("id").eq("email", m_email.strip()).execute()).data
                    if existing:
                        uid = existing[0]["id"]
                        st.warning("Student with this email already exists — will only enroll.")
                    else:
                        tmp_pass = secrets.token_urlsafe(12)
                        auth_resp = sb.auth.admin.create_user({
                            "email": m_email.strip(), "password": tmp_pass,
                            "user_metadata": {"full_name": m_name.strip(), "role": "student"},
                            "email_confirm": True
                        })
                        uid = auth_resp.user.id
                        prof = {"id": uid, "full_name": m_name.strip(),
                                "email": m_email.strip(), "role": "student"}
                        if m_roll.strip(): prof["roll_number"] = m_roll.strip()
                        if m_dept.strip(): prof["department"]  = m_dept.strip()
                        if enroll_sec_m.strip(): prof["section"] = enroll_sec_m.strip()
                        if m_sem: prof["semester"] = int(m_sem)
                        sb.table("profiles").insert(prof).execute()
                        st.success(f"Student **{m_name}** created. Temp password: `{tmp_pass}`")
                        st.caption("Share this password with the student.")

                    # Enroll if subject selected
                    if sel_sub_m_lbl != "(skip)" and enroll_sec_m.strip():
                        sel_sub_m = sub_opts[sel_sub_m_lbl]
                        try:
                            sb.table("class_enrollments").insert({
                                "student_id": uid, "subject_id": sel_sub_m["id"],
                                "section": enroll_sec_m.strip(), "enrolled_by": user_id
                            }).execute()
                            sb.table("notifications").insert({
                                "user_id": uid, "title": "You have been enrolled in a class",
                                "message": (f"You have been enrolled in {sel_sub_m['name']} "
                                            f"— Section {enroll_sec_m.strip()} by your teacher."),
                                "type": "system", "is_read": False
                            }).execute()
                            st.success(f"Enrolled in {sel_sub_m['name']} Section {enroll_sec_m.strip()}.")
                        except Exception:
                            st.info("Account created but enrollment skipped (may already be enrolled).")
                except Exception as e:
                    st.error(f"Failed: {e}")

def _teacher_face_enrollment():
    st.title("🎭 Face Enrollment")
    st.info(
        "Auto-captures 10 photos at 2-second intervals. "
        "Student should face the camera directly in good lighting. "
        "Enrollment is one-time — students use geo-location for future attendance."
    )

    try:
        students = (get_service_client().table("profiles").select("id,full_name,roll_number,email")
                    .eq("role","student").order("full_name").execute()).data or []
    except Exception:
        students = []
        st.error("Could not load students.")
        return
    if not students:
        st.info("No students found.")
        return

    stu_opts = {f"{s.get('roll_number','—')} | {s['full_name']}": s for s in students}
    sel_lbl  = st.selectbox("Select Student", list(stu_opts.keys()), key="enroll_stu")
    sel_stu  = stu_opts[sel_lbl]
    st.caption(f"Enrolling: **{sel_stu['full_name']}** ({sel_stu.get('email','')})")

    # Check if already enrolled
    try:
        already = (get_client().table("faces").select("id")
                   .eq("user_id", sel_stu["id"]).execute()).data or []
        if already:
            st.warning("⚠️ This student already has a face enrolled. Proceeding will replace it.")
    except Exception:
        pass

    TARGET = 10  # number of photos to auto-capture

    # Session state for auto-capture
    key_photos  = f"enroll_photos_{sel_stu['id']}"
    key_running = f"enroll_running_{sel_stu['id']}"
    if key_photos  not in st.session_state: st.session_state[key_photos]  = []
    if key_running not in st.session_state: st.session_state[key_running] = False

    captured = st.session_state[key_photos]
    count    = len(captured)

    col_start, col_reset = st.columns(2)
    if col_start.button("▶️ Start Auto-Capture", type="primary",
                        disabled=st.session_state[key_running] or count >= TARGET):
        st.session_state[key_running] = True
        st.session_state[key_photos]  = []
        st.rerun()

    if col_reset.button("🔄 Reset", disabled=count == 0 and not st.session_state[key_running]):
        st.session_state[key_photos]  = []
        st.session_state[key_running] = False
        st.rerun()

    # Progress bar
    st.progress(count / TARGET, text=f"Photos captured: {count} / {TARGET}")

    # Live camera feed — always shown
    frame = st.camera_input("Camera feed (keep face centred)", key=f"enroll_live_{sel_stu['id']}_{count}")

    if st.session_state[key_running] and frame is not None and count < TARGET:
        # Auto-capture: add this frame
        b64 = base64.b64encode(frame.getvalue()).decode()
        st.session_state[key_photos].append(b64)
        count = len(st.session_state[key_photos])

        if count < TARGET:
            # Inject a 2-second auto-refresh so the next frame is captured
            st.components.v1.html(
                "<script>setTimeout(function(){window.parent.document"
                ".querySelector('iframe').contentWindow.location.reload();},2000);</script>",
                height=0
            )
            st.info(f"📸 Captured {count}/{TARGET} — hold still…")
            st.rerun()
        else:
            st.session_state[key_running] = False
            st.success(f"✅ {TARGET} photos captured! Click **Enroll** below.")

    # Enroll button — only active when enough photos collected
    if count >= TARGET:
        if st.button("🎭 Enroll Face", type="primary", key="do_enroll"):
            with st.spinner(f"Processing {count} photos…"):
                res = face_recognition_service.enroll_face(sel_stu["id"], st.session_state[key_photos])
            if res.get("success"):
                st.success(res.get("message", "Enrolled successfully."))
                st.session_state[key_photos]  = []
                st.session_state[key_running] = False
            else:
                st.error(res.get("message", "Enrollment failed — ensure face is clearly visible."))
                st.session_state[key_photos]  = []


# =============================================================================
# ADMIN SECTIONS
# =============================================================================

def _admin_home():
    st.title(f"Admin Dashboard 👨‍💼")
    _show_notifications()
    st.divider()
    try:
        sb = get_client()
        n_students = (sb.table("profiles").select("id",count="exact").eq("role","student").execute()).count or 0
        n_teachers = (sb.table("profiles").select("id",count="exact").eq("role","teacher").execute()).count or 0
        all_att    = (sb.table("attendance").select("status").execute()).data or []
        total_att  = len(all_att)
        pres_att   = sum(1 for r in all_att if r.get("status")=="Present")
        avg_att    = round(pres_att/total_att*100,1) if total_att else 0.0
        n_recs     = (sb.table("recommendations").select("id",count="exact").eq("status","pending").execute()).count or 0
        c1,c2,c3,c4 = st.columns(4)
        c1.metric("Students",    n_students)
        c2.metric("Teachers",    n_teachers)
        c3.metric("Avg Attendance", f"{avg_att:.1f}%")
        c4.metric("Active AI Tasks", n_recs)
    except Exception:
        st.error("Could not load stats.")
    st.divider()
    # Weekly chart
    try:
        import plotly.graph_objects as go
        week_start = today - datetime.timedelta(days=today.weekday())
        week_days  = [week_start + datetime.timedelta(days=i) for i in range(7)]
        week_strs  = [d.isoformat() for d in week_days]
        recs = (get_client().table("attendance").select("date,status")
                .gte("date",week_strs[0]).lte("date",week_strs[-1]).execute()).data or []
        day_map = {d:{"t":0,"p":0} for d in week_strs}
        for r in recs:
            rd = r.get("date","")
            if rd in day_map:
                day_map[rd]["t"] += 1
                if r.get("status")=="Present": day_map[rd]["p"] += 1
        labels = [d.strftime("%a %d/%m") for d in week_days]
        pcts   = [round(day_map[s]["p"]/day_map[s]["t"]*100,1) if day_map[s]["t"] else 0.0 for s in week_strs]
        fig = go.Figure(go.Bar(x=labels, y=pcts,
                               marker_color=["#2ecc71" if p>=75 else "#e74c3c" for p in pcts],
                               text=[f"{p:.1f}%" for p in pcts], textposition="outside"))
        fig.update_layout(title="Weekly Attendance %", yaxis=dict(range=[0,110]),
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width='stretch')
    except Exception:
        st.error("Could not load chart.")


def _admin_users():
    st.title("👥 User Management")
    tab_view, tab_excel, tab_add, tab_del = st.tabs(["View Users", "📥 Bulk Upload (Excel)", "Add Single User", "Remove User"])

    with tab_view:
        try:
            users = (get_service_client().table("profiles")
                     .select("id,full_name,roll_number,email,role,department,section,semester,created_at")
                     .order("created_at", desc=True).execute()).data or []
        except Exception:
            users = []
            st.error("Could not load users.")
        filt = st.text_input("Search by name / email / roll", key="usr_filt")
        if filt:
            q = filt.lower()
            users = [u for u in users if q in (u.get("full_name","")).lower()
                     or q in (u.get("email","")).lower()
                     or q in (u.get("roll_number","")).lower()]
        if users:
            st.dataframe([{"Roll": u.get("roll_number","—"), "Name": u.get("full_name",""),
                           "Email": u.get("email",""), "Role": u.get("role",""),
                           "Dept": u.get("department","—"), "Section": u.get("section","—"),
                           "Sem": u.get("semester","—")} for u in users],
                         width='stretch', hide_index=True)
        else:
            st.info("No users found.")

    with tab_excel:
        st.subheader("Bulk Upload Users via Excel")
        st.info(
            "Upload a single Excel file to create multiple users at once.\n\n"
            "Required columns: **full_name**, **email**, **role** (student / teacher / admin)\n\n"
            "Optional: roll_number, department, section, semester, password\n\n"
            "If password is blank, a random one is generated. Students will need a password reset."
        )
        # Template download
        try:
            import openpyxl, io
            tmpl = openpyxl.Workbook(); ws = tmpl.active
            ws.append(["full_name","email","role","roll_number","department","section","semester","password"])
            ws.append(["Jane Doe","jane@example.com","student","CS2021001","Computer Science","A","4",""])
            ws.append(["John Smith","john@example.com","teacher","","Computer Science","","","TempPass123"])
            buf = io.BytesIO(); tmpl.save(buf)
            st.download_button("⬇️ Download Template", buf.getvalue(), "users_template.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except Exception:
            pass

        up = st.file_uploader("Upload users .xlsx", type=["xlsx"], key="users_bulk_up")
        if up:
            try:
                import openpyxl, io, secrets
                wb = openpyxl.load_workbook(io.BytesIO(up.read())); ws = wb.active
                hdrs = [str(c.value).strip().lower() if c.value else ""
                        for c in next(ws.iter_rows(min_row=1, max_row=1))]
                required = {"full_name","email","role"}
                if not required.issubset(set(hdrs)):
                    st.error(f"Missing columns. Required: {required}. Found: {set(hdrs)}")
                else:
                    rows = []
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        d = {hdrs[i]: (str(v).strip() if v is not None else "") for i,v in enumerate(row)}
                        if d.get("full_name") and d.get("email") and d.get("role"):
                            rows.append(d)
                    st.write(f"Found **{len(rows)}** users. Preview:")
                    st.dataframe([{k: r.get(k,"") for k in ["full_name","email","role","roll_number","department","section","semester"]}
                                  for r in rows[:5]], width='stretch')

                    if st.button("Import Users", type="primary", key="users_import_btn"):
                        sb = get_service_client()
                        ok, skipped = 0, 0
                        errors = []
                        for r in rows:
                            role_val = r.get("role","student").lower()
                            if role_val not in ("student","teacher","admin"):
                                errors.append(f"{r['email']}: invalid role '{role_val}'")
                                continue
                            try:
                                existing = (sb.table("profiles").select("id").eq("email", r["email"]).execute()).data
                                if existing:
                                    skipped += 1
                                    continue
                                pwd = r.get("password","").strip() or secrets.token_urlsafe(12)
                                auth_resp = sb.auth.admin.create_user({
                                    "email": r["email"], "password": pwd,
                                    "user_metadata": {"full_name": r["full_name"], "role": role_val},
                                    "email_confirm": True
                                })
                                uid = auth_resp.user.id if auth_resp.user else None
                                if not uid:
                                    errors.append(f"{r['email']}: auth creation failed")
                                    continue
                                prof = {"id": uid, "full_name": r["full_name"],
                                        "email": r["email"], "role": role_val}
                                if r.get("roll_number"):  prof["roll_number"] = r["roll_number"]
                                if r.get("department"):   prof["department"]  = r["department"]
                                if r.get("section"):      prof["section"]     = r["section"]
                                if r.get("semester","").isdigit(): prof["semester"] = int(r["semester"])
                                sb.table("profiles").insert(prof).execute()
                                ok += 1
                            except Exception as ex:
                                errors.append(f"{r['email']}: {ex}")
                        st.success(f"Created {ok} users. {skipped} already existed.")
                        if errors:
                            with st.expander(f"⚠️ {len(errors)} error(s)"):
                                for e in errors: st.caption(e)
            except Exception as e:
                st.error(f"Error reading file: {e}")

    with tab_add:
        st.subheader("Add Single User")
        with st.form("admin_add_user"):
            a_email    = st.text_input("Email *")
            a_name     = st.text_input("Full Name *")
            a_role     = st.selectbox("Role *", ["student","teacher","admin"])
            a_roll     = st.text_input("Roll Number (students)")
            a_dept     = st.text_input("Department")
            a_section  = st.text_input("Section")
            a_sem      = st.number_input("Semester", min_value=1, max_value=12, value=None, step=1)
            a_pass     = st.text_input("Temporary Password *", type="password")
            a_sub      = st.form_submit_button("Create User")
        if a_sub:
            if not a_email or not a_name or not a_pass:
                st.error("Email, name, and password are required.")
            else:
                try:
                    sb = get_service_client()
                    auth_resp = sb.auth.admin.create_user({
                        "email": a_email, "password": a_pass,
                        "user_metadata": {"full_name": a_name, "role": a_role},
                        "email_confirm": True
                    })
                    uid = auth_resp.user.id
                    profile = {"id": uid, "full_name": a_name, "email": a_email, "role": a_role}
                    if a_roll:    profile["roll_number"] = a_roll.strip()
                    if a_dept:    profile["department"]  = a_dept.strip()
                    if a_section: profile["section"]     = a_section.strip()
                    if a_sem:     profile["semester"]    = int(a_sem)
                    sb.table("profiles").insert(profile).execute()
                    st.success(f"User '{a_name}' created.")
                except Exception as e:
                    st.error(f"Failed: {e}")

    with tab_del:
        try:
            users_all = (get_service_client().table("profiles")
                         .select("id,full_name,email,role").order("full_name").execute()).data or []
        except Exception:
            users_all = []
        if not users_all:
            st.info("No users.")
            return
        del_opts = {f"{u['full_name']} ({u['email']}) [{u['role']}]": u for u in users_all}
        del_lbl  = st.selectbox("Select user to delete", list(del_opts.keys()), key="del_usr")
        del_usr  = del_opts[del_lbl]
        st.warning(f"⚠️ This permanently deletes **{del_usr['full_name']}** and all their data.")
        if st.button("Confirm Delete", type="primary", key="del_btn"):
            try:
                sb = get_service_client()
                uid = del_usr["id"]
                # Delete dependent records first to avoid FK violations
                sb.table("notifications").delete().eq("user_id", uid).execute()
                sb.table("class_enrollments").delete().eq("student_id", uid).execute()
                sb.table("recommendations").delete().eq("student_id", uid).execute()
                sb.table("attendance").delete().eq("student_id", uid).execute()
                sb.table("faces").delete().eq("user_id", uid).execute()
                # Now safe to delete the profile (cascades to auth.users)
                sb.table("profiles").delete().eq("id", uid).execute()
                st.success("User deleted.")
                st.rerun()
            except Exception as e:
                st.error(f"Failed: {e}")


def _admin_timetable():
    st.title("🗓️ Timetable Management")
    try:
        sb = get_client()
        subjects = (sb.table("subjects").select("id,name,code").order("name").execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")

    tab_view, tab_add, tab_excel_tt, tab_sub = st.tabs(["View All", "Add Entry", "Upload Timetable (Excel)", "Manage Subjects"])

    with tab_view:
        view_day = st.selectbox("Filter by Day", ["All"]+DAYS, key="adm_tt_day")
        try:
            q = get_client().table("timetable").select("id,section,day,start_time,end_time,room_number,subjects(name,code)")
            if view_day != "All": q = q.eq("day", view_day)
            entries = q.order("day").order("start_time").execute().data or []
            if entries:
                rows = []
                for e in entries:
                    si = e.get("subjects") or {}
                    rows.append({"Subject": si.get("name","?") if isinstance(si,dict) else "?",
                                 "Code":    si.get("code","—") if isinstance(si,dict) else "—",
                                 "Section": e.get("section","—"), "Day": e.get("day","—"),
                                 "Start":   str(e.get("start_time",""))[:5],
                                 "End":     str(e.get("end_time",""))[:5],
                                 "Room":    e.get("room_number","—")})
                st.dataframe(rows, width='stretch', hide_index=True)
            else:
                st.info("No entries.")
        except Exception:
            st.error("Could not load timetable.")

    with tab_add:
        if not subjects:
            st.info("No subjects. Add subjects first.")
        else:
            sub_opts = {f"{s['name']} ({s['code']})": s["id"] for s in subjects}
            with st.form("adm_tt_add"):
                sel_sub = st.selectbox("Subject", list(sub_opts.keys()))
                section = st.text_input("Section", placeholder="e.g. CS-A")
                day_sel = st.selectbox("Day", DAYS)
                c1,c2   = st.columns(2)
                t_start = c1.time_input("Start", value=datetime.time(9,0))
                t_end   = c2.time_input("End",   value=datetime.time(10,0))
                room    = st.text_input("Room", placeholder="e.g. 101")
                sub_tt  = st.form_submit_button("Add")
            if sub_tt:
                if not section.strip() or not room.strip():
                    st.error("Section and room required.")
                elif t_start >= t_end:
                    st.error("Start must be before end.")
                else:
                    try:
                        existing = (get_client().table("timetable").select("start_time,end_time")
                                    .eq("section",section.strip()).eq("day",day_sel).execute()).data or []
                        overlap = any(
                            not (t_end.strftime("%H:%M:%S") <= e["start_time"] or
                                 t_start.strftime("%H:%M:%S") >= e["end_time"])
                            for e in existing)
                        if overlap:
                            st.error("Slot overlaps with existing entry.")
                        else:
                            get_client().table("timetable").insert({
                                "subject_id": sub_opts[sel_sub], "section": section.strip(),
                                "day": day_sel, "start_time": t_start.strftime("%H:%M:%S"),
                                "end_time": t_end.strftime("%H:%M:%S"), "room_number": room.strip()
                            }).execute()
                            st.success("Entry added.")
                    except Exception as e:
                        st.error(f"Error: {e}")

    with tab_excel_tt:
        st.subheader("Upload Timetable via Excel")
        st.info(
            "Upload an Excel file to bulk-add timetable entries.\n\n"
            "Required columns: **subject_code**, **section**, **day**, **start_time** (HH:MM), **end_time** (HH:MM), **room**\n\n"
            "Day must be: Monday, Tuesday, Wednesday, Thursday, or Friday"
        )
        try:
            import openpyxl, io
            tmpl = openpyxl.Workbook(); ws = tmpl.active
            ws.append(["subject_code","section","day","start_time","end_time","room"])
            ws.append(["CS301","A","Monday","09:00","10:00","101"])
            ws.append(["CS301","A","Wednesday","11:00","12:00","101"])
            buf = io.BytesIO(); tmpl.save(buf)
            st.download_button("⬇️ Download Template", buf.getvalue(), "timetable_template.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except Exception:
            pass
        up_tt = st.file_uploader("Upload timetable .xlsx", type=["xlsx"], key="adm_tt_excel_up")
        if up_tt:
            try:
                import openpyxl, io
                wb = openpyxl.load_workbook(io.BytesIO(up_tt.read())); ws = wb.active
                hdrs = [str(c.value).strip().lower() if c.value else ""
                        for c in next(ws.iter_rows(min_row=1, max_row=1))]
                req = {"subject_code","section","day","start_time","end_time","room"}
                if not req.issubset(set(hdrs)):
                    st.error(f"Missing columns. Need: {req}. Found: {set(hdrs)}")
                else:
                    rows = []
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        d = {hdrs[i]: (str(v).strip() if v is not None else "") for i,v in enumerate(row)}
                        if d.get("subject_code"): rows.append(d)
                    st.write(f"Found **{len(rows)}** entries. Preview:")
                    st.dataframe(rows[:5], width='stretch')
                    if st.button("Import Timetable", type="primary", key="adm_tt_import_btn"):
                        # Build subject code → id map
                        try:
                            all_subs = (get_service_client().table("subjects")
                                        .select("id,name,code").execute()).data or []
                            code_map = {s["code"].upper(): s for s in all_subs}
                        except Exception:
                            code_map = {}
                        ok, fail_msgs = 0, []
                        for d in rows:
                            code = d.get("subject_code","").upper()
                            if code not in code_map:
                                fail_msgs.append(f"Subject code '{code}' not found — skipped.")
                                continue
                            sub = code_map[code]
                            day_val = d.get("day","").capitalize()
                            if day_val not in DAYS:
                                fail_msgs.append(f"Invalid day '{day_val}' — skipped.")
                                continue
                            def _norm(t):
                                t = str(t).strip()
                                return t + ":00" if len(t) == 5 else t
                            ts = _norm(d.get("start_time",""))
                            te = _norm(d.get("end_time",""))
                            sec = d.get("section","").strip()
                            rm  = d.get("room","").strip()
                            try:
                                existing = (get_service_client().table("timetable")
                                            .select("start_time,end_time")
                                            .eq("section",sec).eq("day",day_val).execute()).data or []
                                overlap = any(not (te <= e["start_time"] or ts >= e["end_time"])
                                              for e in existing)
                                if overlap:
                                    fail_msgs.append(f"Overlap: {code} {day_val} {ts}-{te} Sec {sec}")
                                    continue
                                get_service_client().table("timetable").insert({
                                    "subject_id": sub["id"], "section": sec,
                                    "day": day_val, "start_time": ts,
                                    "end_time": te, "room_number": rm
                                }).execute()
                                ok += 1
                            except Exception as ex:
                                fail_msgs.append(f"Row error: {ex}")
                        st.success(f"Imported {ok} timetable entries.")
                        if fail_msgs:
                            with st.expander(f"⚠️ {len(fail_msgs)} issue(s)"):
                                for m in fail_msgs: st.caption(m)
            except Exception as e:
                st.error(f"Error: {e}")

    with tab_sub:
        st.subheader("Manage Subjects")
        tab_sub_add, tab_sub_excel, tab_sub_list = st.tabs(["Add Subject", "Bulk Upload (Excel)", "View Subjects"])

        with tab_sub_add:
            try:
                teachers = (get_service_client().table("profiles").select("id,full_name")
                            .eq("role","teacher").order("full_name").execute()).data or []
            except Exception:
                teachers = []
            if not teachers:
                st.warning("No teachers found. Add teachers first via User Management.")
            with st.form("adm_sub_add"):
                s_name    = st.text_input("Subject Name *")
                s_code    = st.text_input("Subject Code *", placeholder="e.g. CS301")
                s_dept    = st.text_input("Department")
                s_sem     = st.number_input("Semester", min_value=1, max_value=12, value=None, step=1)
                t_opts    = {t["full_name"]: t["id"] for t in teachers}
                t_choices = ["(none)"] + list(t_opts.keys())
                s_teacher = st.selectbox("Assign Teacher", t_choices)
                sub_sub   = st.form_submit_button("Add Subject")
            if sub_sub:
                if not s_name.strip() or not s_code.strip():
                    st.error("Name and code required.")
                else:
                    try:
                        payload = {"name": s_name.strip(), "code": s_code.strip()}
                        if s_dept: payload["department"] = s_dept.strip()
                        if s_sem:  payload["semester"]   = int(s_sem)
                        if s_teacher != "(none)": payload["teacher_id"] = t_opts[s_teacher]
                        get_service_client().table("subjects").insert(payload).execute()
                        st.success(f"Subject '{s_name}' added.")
                    except Exception as e:
                        st.error(f"Error: {e}")

        with tab_sub_excel:
            st.info(
                "Upload an Excel file to bulk-add subjects.\n\n"
                "Required columns: **name**, **code**\n\n"
                "Optional: department, semester, teacher_email"
            )
            try:
                import openpyxl, io
                tmpl = openpyxl.Workbook(); ws = tmpl.active
                ws.append(["name","code","department","semester","teacher_email"])
                ws.append(["Data Structures","CS301","Computer Science","3","teacher@example.com"])
                buf = io.BytesIO(); tmpl.save(buf)
                st.download_button("⬇️ Download Template", buf.getvalue(), "subjects_template.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            except Exception:
                pass
            up = st.file_uploader("Upload subjects .xlsx", type=["xlsx"], key="sub_bulk_up")
            if up:
                try:
                    import openpyxl, io
                    wb = openpyxl.load_workbook(io.BytesIO(up.read())); ws = wb.active
                    hdrs = [str(c.value).strip().lower() if c.value else ""
                            for c in next(ws.iter_rows(min_row=1, max_row=1))]
                    if "name" not in hdrs or "code" not in hdrs:
                        st.error("Missing required columns: name, code")
                    else:
                        rows = []
                        for row in ws.iter_rows(min_row=2, values_only=True):
                            d = {hdrs[i]: (str(v).strip() if v is not None else "") for i,v in enumerate(row)}
                            if d.get("name") and d.get("code"): rows.append(d)
                        st.write(f"Found **{len(rows)}** subjects. Preview:")
                        st.dataframe(rows[:5], width='stretch')
                        if st.button("Import Subjects", type="primary", key="sub_import_btn"):
                            try:
                                all_t = (get_service_client().table("profiles").select("id,email")
                                         .eq("role","teacher").execute()).data or []
                                email_to_id = {t["email"].lower(): t["id"] for t in all_t}
                            except Exception:
                                email_to_id = {}
                            ok, fail = 0, 0
                            for r in rows:
                                try:
                                    payload = {"name": r["name"], "code": r["code"].upper()}
                                    if r.get("department"): payload["department"] = r["department"]
                                    if r.get("semester","").isdigit(): payload["semester"] = int(r["semester"])
                                    te = r.get("teacher_email","").lower()
                                    if te and te in email_to_id: payload["teacher_id"] = email_to_id[te]
                                    get_service_client().table("subjects").insert(payload).execute()
                                    ok += 1
                                except Exception:
                                    fail += 1
                            st.success(f"Imported {ok} subjects. {fail} skipped.")
                except Exception as e:
                    st.error(f"Error: {e}")

        with tab_sub_list:
            try:
                all_subs = (get_service_client().table("subjects")
                            .select("id,name,code,department,semester,profiles(full_name)")
                            .order("name").execute()).data or []
                if all_subs:
                    rows = []
                    for s in all_subs:
                        p = s.get("profiles") or {}
                        rows.append({"Name": s["name"], "Code": s["code"],
                                     "Dept": s.get("department","—"), "Sem": s.get("semester","—"),
                                     "Teacher": p.get("full_name","—") if isinstance(p,dict) else "—"})
                    st.dataframe(rows, width='stretch', hide_index=True)
                else:
                    st.info("No subjects yet.")
            except Exception:
                st.error("Could not load subjects.")


def _admin_reports():
    st.title("📊 Reports")
    try:
        subjects = (get_client().table("subjects").select("id,name,code").order("name").execute()).data or []
    except Exception:
        subjects = []
        st.error("Could not load subjects.")
        return
    if not subjects:
        st.info("No subjects.")
        return
    sub_opts = {f"{s['name']} ({s['code']})": s for s in subjects}
    sel_lbl  = st.selectbox("Subject", list(sub_opts.keys()), key="adm_rpt_sub")
    sel_sub  = sub_opts[sel_lbl]
    c1,c2    = st.columns(2)
    from_d   = c1.date_input("From", value=today-datetime.timedelta(days=30), key="adm_rpt_from")
    to_d     = c2.date_input("To",   value=today, key="adm_rpt_to")
    if from_d > to_d:
        st.error("From must be before To.")
        return
    col_pdf, col_xl = st.columns(2)
    with col_pdf:
        if st.button("Generate PDF", key="adm_pdf"):
            try:
                data  = report_service.generate_pdf_report(sel_sub["id"], from_d.isoformat(), to_d.isoformat())
                fname = report_service.get_report_filename(sel_sub["code"], from_d.isoformat(), to_d.isoformat(), "pdf")
                st.download_button("⬇️ Download PDF", data, fname, "application/pdf")
            except ValueError as e: st.warning(str(e))
            except Exception: st.error("Failed.")
    with col_xl:
        if st.button("Generate Excel", key="adm_xl"):
            try:
                data  = report_service.generate_excel_report(sel_sub["id"], from_d.isoformat(), to_d.isoformat())
                fname = report_service.get_report_filename(sel_sub["code"], from_d.isoformat(), to_d.isoformat(), "xlsx")
                st.download_button("⬇️ Download Excel", data, fname,
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            except ValueError as e: st.warning(str(e))
            except Exception: st.error("Failed.")


def _admin_geofence():
    st.title("📍 Geo-Fence Configuration")
    try:
        fences = (get_client().table("geo_fence")
                  .select("id,name,center_latitude,center_longitude,radius_meters,is_active")
                  .order("id").execute()).data or []
    except Exception:
        fences = []
        st.error("Could not load fences.")
    if fences:
        import pandas as pd
        df = pd.DataFrame(fences)[["name","center_latitude","center_longitude","radius_meters","is_active"]]
        df.columns = ["Name","Lat","Lng","Radius (m)","Active"]
        st.dataframe(df, width='stretch', hide_index=True)
    else:
        st.info("No geo-fences configured.")
    st.divider()
    existing = fences[0] if fences else {}
    with st.form("gf_form"):
        gf_name = st.text_input("Campus Name", value=existing.get("name",""))
        c1,c2   = st.columns(2)
        gf_lat  = c1.number_input("Center Lat", value=float(existing.get("center_latitude",0.0)), format="%.6f")
        gf_lng  = c2.number_input("Center Lng", value=float(existing.get("center_longitude",0.0)), format="%.6f")
        gf_rad  = st.number_input("Radius (m)", value=float(existing.get("radius_meters",500.0)), min_value=10.0)
        gf_act  = st.checkbox("Active", value=bool(existing.get("is_active",True)))
        gf_sub  = st.form_submit_button("Save")
    if gf_sub:
        if not gf_name.strip():
            st.error("Name required.")
        else:
            try:
                payload = {"name":gf_name.strip(),"center_latitude":gf_lat,
                           "center_longitude":gf_lng,"radius_meters":gf_rad,"is_active":gf_act}
                if existing.get("id"):
                    get_client().table("geo_fence").update(payload).eq("id",existing["id"]).execute()
                else:
                    get_client().table("geo_fence").insert(payload).execute()
                st.success("Saved.")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")


def _admin_face_enrollment():
    st.title("🎭 Face Enrollment Management")
    try:
        students = (get_client().table("profiles").select("id,full_name,roll_number,email,department")
                    .eq("role","student").order("full_name").execute()).data or []
        enrolled_ids = {r["user_id"] for r in (get_client().table("faces").select("user_id").execute()).data or []}
    except Exception:
        students, enrolled_ids = [], set()
        st.error("Could not load data.")
    if not students:
        st.info("No students.")
        return
    rows = [{"Roll": s.get("roll_number","—"), "Name": s["full_name"],
             "Email": s.get("email",""), "Dept": s.get("department",""),
             "Enrolled": "✅" if s["id"] in enrolled_ids else "❌"} for s in students]
    import pandas as pd
    st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)
    st.divider()
    enrolled = [s for s in students if s["id"] in enrolled_ids]
    if enrolled:
        st.subheader("Clear Enrollment")
        opts = {f"{s.get('roll_number','—')} | {s['full_name']}": s for s in enrolled}
        sel_lbl = st.selectbox("Student", list(opts.keys()), key="clr_enroll")
        sel_stu = opts[sel_lbl]
        st.warning(f"This deletes all face data for **{sel_stu['full_name']}**.")
        if st.button("Clear", type="primary", key="clr_btn"):
            try:
                get_client().table("faces").delete().eq("user_id",sel_stu["id"]).execute()
                st.success("Cleared.")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")


def _admin_analytics():
    st.title("📈 Analytics")
    try:
        sb = get_client()
        # Attendance by class/section
        att = (sb.table("attendance").select("student_id,status,subject_id,subjects(name)")
               .execute()).data or []
        if not att:
            st.info("No attendance data yet.")
            return
        from collections import Counter
        subject_counts = Counter()
        subject_present = Counter()
        for r in att:
            si = r.get("subjects") or {}
            sname = si.get("name","Unknown") if isinstance(si,dict) else "Unknown"
            subject_counts[sname] += 1
            if r.get("status") == "Present":
                subject_present[sname] += 1
        rows = [{"Subject": s, "Total": subject_counts[s],
                 "Present": subject_present[s],
                 "Attendance %": f"{subject_present[s]/subject_counts[s]*100:.1f}%"}
                for s in sorted(subject_counts)]
        st.subheader("Attendance by Subject")
        st.dataframe(rows, width='stretch', hide_index=True)
    except Exception:
        st.error("Could not load analytics.")


# =============================================================================
# ROUTER
# =============================================================================
if role == "student":
    if section == "🏠 Home":              _student_home()
    elif section == "📋 Mark Attendance": _student_attendance()
    elif section == "🤖 AI Tasks":        _student_ai()
    elif section == "🗓️ Timetable":       _student_timetable()
    elif section == "🔔 Notifications":
        st.title("🔔 Notifications")
        _show_notifications()

elif role == "teacher":
    if section == "🏠 Home":               _teacher_home()
    elif section == "📷 QR Attendance":    _teacher_qr()
    elif section == "✏️ Manual Attendance": _teacher_manual()
    elif section == "📋 Attendance Records": _teacher_records()
    elif section == "🗓️ Timetable":         _teacher_timetable()
    elif section == "📊 Reports":           _teacher_reports()
    elif section == "👥 Upload Students":   _teacher_upload_students()
    elif section == "🎭 Face Enrollment":   _teacher_face_enrollment()

elif role == "admin":
    if section == "🏠 Home":           _admin_home()
    elif section == "👥 Users":        _admin_users()
    elif section == "🗓️ Timetable":    _admin_timetable()
    elif section == "📊 Reports":      _admin_reports()
    elif section == "📍 Geo-Fence":    _admin_geofence()
    elif section == "🎭 Face Enrollment": _admin_face_enrollment()
    elif section == "📈 Analytics":    _admin_analytics()



