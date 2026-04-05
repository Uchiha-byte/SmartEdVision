"""
AI Tasks page for SmartEdVision.

Provides two sections for students:
  - Recommendations: generate and manage personalized learning tasks
  - Chat: ask the AI agent academic or career-related questions

Requirements: 6.2, 6.3, 6.4, 6.5, 6.8, 6.9, 7.1, 7.2, 7.3
"""
import datetime

import streamlit as st

from utils.helpers import require_auth, require_role
from utils.supabase_client import get_client
from services import ai_agent

# ── Auth guards ───────────────────────────────────────────────────────────────
require_auth()
require_role("student")

st.set_page_config(page_title="AI Tasks — SmartEdVision", page_icon="🤖", layout="wide")

user_id = st.session_state.get("user_id", "")
profile = st.session_state.get("profile", {})
full_name = profile.get("full_name", "Student") if profile else "Student"

st.title("🤖 AI Tasks")
st.caption(f"Personalized learning recommendations and AI chat for {full_name}")
st.divider()

# =============================================================================
# SECTION 1: RECOMMENDATIONS
# =============================================================================
st.subheader("📚 Recommendations")

if st.button("✨ Get Recommendations", use_container_width=False):
    with st.spinner("Generating personalized recommendations..."):
        result = ai_agent.generate_recommendations(user_id)

    if not result.get("has_free_period", False):
        # Requirement 6.9: no free periods today
        st.info("No free periods found today.")
    else:
        recs = result.get("recommendations", [])
        if recs:
            st.success(result.get("message", f"Generated {len(recs)} recommendation(s)."))
            st.session_state["_ai_tasks_recs_refreshed"] = True
        else:
            st.info("No recommendations were generated. Try again later.")

st.divider()

# Load pending recommendations from Supabase to display with status buttons
# Requirement 6.5: display each recommendation in st.expander
priority_order = {"high": 0, "medium": 1, "low": 2}
priority_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}

try:
    supabase = get_client()
    recs_resp = (
        supabase.table("recommendations")
        .select("id, title, description, type, subject, estimated_minutes, priority, reason, status")
        .eq("student_id", user_id)
        .eq("status", "pending")
        .order("generated_at", desc=True)
        .execute()
    )
    pending_recs = recs_resp.data or []
    pending_recs.sort(key=lambda r: priority_order.get(r.get("priority", "low"), 2))

    if not pending_recs:
        st.info("No pending recommendations. Click 'Get Recommendations' to generate new ones.")
    else:
        st.write(f"**{len(pending_recs)} pending recommendation(s):**")
        for rec in pending_recs:
            rec_id = rec.get("id")
            priority = rec.get("priority", "medium")
            icon = priority_icon.get(priority, "⚪")
            label = f"{icon} [{priority.upper()}] {rec.get('title', 'Recommendation')}"

            with st.expander(label):
                st.write(rec.get("description", ""))

                col1, col2, col3, col4 = st.columns(4)
                col1.caption(f"**Type:** {rec.get('type', '—')}")
                col2.caption(f"**Subject:** {rec.get('subject', '—')}")
                col3.caption(f"**Duration:** {rec.get('estimated_minutes', '—')} min")
                col4.caption(f"**Priority:** {priority}")

                if rec.get("reason"):
                    st.caption(f"_Reason: {rec['reason']}_")

                st.write("")
                btn_col1, btn_col2, _ = st.columns([1, 1, 4])

                # Requirement 6.8: Complete button
                if btn_col1.button("✅ Complete", key=f"complete_{rec_id}"):
                    try:
                        supabase.table("recommendations").update({
                            "status": "completed",
                            "completed_at": datetime.datetime.utcnow().isoformat(),
                        }).eq("id", rec_id).execute()
                        st.success("Marked as completed!")
                        st.rerun()
                    except Exception:
                        st.error("Failed to update recommendation status. Please try again.")

                # Requirement 6.8: Skip button
                if btn_col2.button("⏭️ Skip", key=f"skip_{rec_id}"):
                    try:
                        supabase.table("recommendations").update({
                            "status": "skipped",
                        }).eq("id", rec_id).execute()
                        st.info("Recommendation skipped.")
                        st.rerun()
                    except Exception:
                        st.error("Failed to update recommendation status. Please try again.")

except Exception:
    st.error("Failed to load recommendations. Please try again later.")

st.divider()

# =============================================================================
# SECTION 2: CHAT
# =============================================================================
st.subheader("💬 Chat with AI Advisor")
st.caption("Ask academic or career-related questions and get personalized guidance.")

# Requirement 7.1 / 7.2: initialise chat history in session state
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

# Display existing chat messages
for msg in st.session_state["chat_history"]:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

# Requirement 7.1: chat input
question = st.chat_input("Ask me anything about your studies or career...")

if question:
    # Append user message and display it
    st.session_state["chat_history"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)

    # Call AI agent
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = ai_agent.chat_with_agent(user_id, question)

        if response.get("success"):
            # Requirement 7.2: display answer
            answer = response.get("answer", "")
            st.write(answer)
            st.session_state["chat_history"].append({"role": "assistant", "content": answer})
        else:
            # Requirement 7.3: show error if success=False
            error_msg = response.get("answer", "Sorry, I couldn't process your question right now. Please try again later.")
            st.error(error_msg)
            st.session_state["chat_history"].append({"role": "assistant", "content": error_msg})
