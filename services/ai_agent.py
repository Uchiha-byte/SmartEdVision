"""
AI Agent service for SmartEdVision.

Provides personalized learning recommendations and a chat interface
powered by the Google Gemini API (gemini-1.5-flash), with a rule-based
fallback engine for when the API is unavailable.

Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.9, 7.1, 7.2, 7.3, 15.1
"""
import json
import logging
import os
import datetime

import google.genai as genai
from google.genai import types as genai_types
from dotenv import load_dotenv

from utils.supabase_client import get_client
from services.timetable_service import get_free_periods

load_dotenv()

logger = logging.getLogger(__name__)

# Configure Gemini client
_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
_gemini_client = genai.Client(api_key=_GEMINI_API_KEY) if _GEMINI_API_KEY else None

_MODEL_NAME = "gemini-2.5-flash"


# ---------------------------------------------------------------------------
# Pure helper functions
# ---------------------------------------------------------------------------

def build_recommendation_prompt(context: dict, free_periods: list) -> str:
    """Assemble a structured Gemini prompt for personalized recommendations.

    Pure function: builds a prompt string from student context and free
    period data, enforcing a strict 5-recommendation JSON output format.

    Args:
        context: Student context dict containing:
            - profile: dict with full_name, department, semester, interests,
              career_goal, learning_style
            - scores: list of dicts with subject, score_percentage,
              assessment_type
            - attendance_percentage: float
        free_periods: List of free period dicts with start, end,
            duration_minutes.

    Returns:
        Prompt string ready to send to the Gemini API.

    Requirements: 6.3
    """
    profile = context.get("profile", {})
    scores = context.get("scores", [])
    attendance_pct = context.get("attendance_percentage", 0.0)

    interests = profile.get("interests") or []
    if isinstance(interests, list):
        interests_str = ", ".join(interests) if interests else "Not specified"
    else:
        interests_str = str(interests)

    prompt = f"""You are an academic productivity assistant. Generate exactly 5 personalized learning recommendations for the following student.

## Student Profile
- Name: {profile.get('full_name', 'Student')}
- Department: {profile.get('department', 'Not specified')}
- Semester: {profile.get('semester', 'Not specified')}
- Interests: {interests_str}
- Career Goal: {profile.get('career_goal', 'Not specified')}
- Learning Style: {profile.get('learning_style', 'visual')}
- Overall Attendance: {attendance_pct:.1f}%

## Academic Scores
{json.dumps(scores, indent=2)}

## Free Periods Today
{json.dumps(free_periods, indent=2)}

## Instructions
Generate EXACTLY 5 recommendations following these rules:
1. Include at least one revision task for EACH subject where score_percentage < 60%
2. Include at least one task related to the student's career goal
3. Include at least one quick task that takes less than 15 minutes
4. Tailor tasks to the student's learning style and interests
5. Prioritize subjects with low scores as high priority

Return ONLY a valid JSON object with no markdown formatting, no code fences, no extra text.
The response must be exactly this structure:
{{
  "recommendations": [
    {{
      "title": "string",
      "description": "string",
      "type": "revision|quiz|coding|reading|skill_building",
      "subject": "string",
      "estimated_minutes": integer,
      "priority": "high|medium|low",
      "reason": "string"
    }}
  ]
}}"""

    return prompt


def build_chat_prompt(context: dict, question: str) -> str:
    """Assemble a context-aware chat prompt for the Gemini API.

    Pure function: builds a prompt string that includes the student's
    academic context and the user's question, with a 200-word response
    limit instruction.

    Args:
        context: Student context dict containing a 'profile' key with
            department, semester, interests, and career_goal fields.
        question: The student's question string.

    Returns:
        Prompt string ready to send to the Gemini API.

    Requirements: 7.1
    """
    profile = context.get("profile", {})

    interests = profile.get("interests") or []
    if isinstance(interests, list):
        interests_str = ", ".join(interests) if interests else "Not specified"
    else:
        interests_str = str(interests)

    prompt = f"""You are a helpful academic and career advisor for a college student.

## Student Context
- Department: {profile.get('department', 'Not specified')}
- Semester: {profile.get('semester', 'Not specified')}
- Interests: {interests_str}
- Career Goal: {profile.get('career_goal', 'Not specified')}

## Student's Question
{question}

## Instructions
Answer the student's question in a helpful, concise, and encouraging manner.
Limit your response to 200 words maximum.
Tailor your advice to the student's department, interests, and career goal."""

    return prompt


def fallback_recommendations(context: dict) -> list:
    """Generate rule-based recommendations when the Gemini API is unavailable.

    Pure function: creates revision tasks for subjects with score < 60%.
    If no weak subjects exist, returns one general reading task.
    Caps the result at 5 recommendations.

    Args:
        context: Student context dict containing a 'scores' list of dicts
            with 'subject' and 'score_percentage' fields.

    Returns:
        List of recommendation dicts (up to 5), each containing:
        title, description, type, subject, estimated_minutes, priority, reason.

    Requirements: 6.6, 6.7, 15.1
    """
    scores = context.get("scores", [])
    recommendations = []

    for score_entry in scores:
        subject = score_entry.get("subject", "Unknown Subject")
        score_pct = score_entry.get("score_percentage", 100.0)

        if score_pct < 60.0:
            recommendations.append({
                "title": f"Revise {subject}",
                "description": (
                    f"Your score in {subject} is {score_pct:.1f}%, which is below 60%. "
                    f"Review your notes, re-read key chapters, and attempt practice problems "
                    f"to strengthen your understanding."
                ),
                "type": "revision",
                "subject": subject,
                "estimated_minutes": 45,
                "priority": "high",
                "reason": f"Score is {score_pct:.1f}%, below the 60% threshold.",
            })

    if not recommendations:
        recommendations.append({
            "title": "General Academic Reading",
            "description": (
                "Use your free period to read ahead in your course materials or explore "
                "supplementary resources related to your current semester topics."
            ),
            "type": "reading",
            "subject": "General",
            "estimated_minutes": 30,
            "priority": "medium",
            "reason": "No weak subjects detected. Proactive reading supports long-term retention.",
        })

    return recommendations[:5]


# ---------------------------------------------------------------------------
# Context fetching helper
# ---------------------------------------------------------------------------

def _get_student_context(student_id: str) -> dict:
    """Fetch student profile, scores, and attendance stats from Supabase.

    Args:
        student_id: UUID of the student.

    Returns:
        Dict with keys: profile, scores, attendance_percentage.
    """
    supabase = get_client()

    # Fetch profile
    profile_resp = (
        supabase.table("profiles")
        .select("full_name, department, semester, section, interests, career_goal, learning_style")
        .eq("id", student_id)
        .single()
        .execute()
    )
    profile = profile_resp.data or {}

    # Fetch student scores joined with subjects
    scores_resp = (
        supabase.table("student_scores")
        .select("score, max_score, assessment_type, subjects(name)")
        .eq("student_id", student_id)
        .execute()
    )
    raw_scores = scores_resp.data or []

    # Aggregate scores per subject (average score_percentage)
    subject_totals: dict = {}
    for row in raw_scores:
        subject_name = (row.get("subjects") or {}).get("name", "Unknown")
        score = row.get("score", 0)
        max_score = row.get("max_score", 1) or 1
        pct = (score / max_score) * 100.0
        assessment_type = row.get("assessment_type", "")

        if subject_name not in subject_totals:
            subject_totals[subject_name] = {
                "subject": subject_name,
                "score_percentage": pct,
                "assessment_type": assessment_type,
            }
        else:
            # Average with existing
            existing = subject_totals[subject_name]["score_percentage"]
            subject_totals[subject_name]["score_percentage"] = (existing + pct) / 2.0

    scores = list(subject_totals.values())

    # Fetch attendance stats
    attendance_resp = (
        supabase.table("attendance")
        .select("status")
        .eq("student_id", student_id)
        .execute()
    )
    attendance_records = attendance_resp.data or []
    total = len(attendance_records)
    present = sum(1 for r in attendance_records if r.get("status") == "Present")
    attendance_pct = (present / total * 100.0) if total > 0 else 0.0

    return {
        "profile": profile,
        "scores": scores,
        "attendance_percentage": attendance_pct,
    }


def _save_recommendations(student_id: str, recommendations: list) -> None:
    """Insert recommendation records into the recommendations table.

    Args:
        student_id: UUID of the student.
        recommendations: List of recommendation dicts.
    """
    supabase = get_client()
    records = []
    for rec in recommendations:
        records.append({
            "student_id": student_id,
            "title": rec.get("title", ""),
            "description": rec.get("description", ""),
            "type": rec.get("type", "reading"),
            "subject": rec.get("subject", ""),
            "estimated_minutes": rec.get("estimated_minutes", 30),
            "priority": rec.get("priority", "medium"),
            "reason": rec.get("reason", ""),
            "status": "pending",
        })
    if records:
        supabase.table("recommendations").insert(records).execute()


def _clean_gemini_response(text: str) -> str:
    """Strip markdown code fences from a Gemini response string.

    Args:
        text: Raw response text from Gemini.

    Returns:
        Cleaned string with code fences removed.
    """
    text = text.strip()
    if text.startswith("```"):
        # Remove opening fence (e.g. ```json or ```)
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1:]
    if text.endswith("```"):
        text = text[: text.rfind("```")]
    return text.strip()


# ---------------------------------------------------------------------------
# Public service functions
# ---------------------------------------------------------------------------

def generate_recommendations(student_id: str) -> dict:
    """Generate personalized learning recommendations for a student.

    Checks for free periods first; returns early if none exist.
    Calls the Gemini API to generate 5 recommendations. On any failure,
    silently falls back to the rule-based engine. Saves recommendations
    to the `recommendations` table with status='pending'.

    Args:
        student_id: UUID of the student.

    Returns:
        Dict with keys:
            - has_free_period (bool)
            - recommendations (list) — present only when has_free_period=True
            - message (str)

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.9, 15.1
    """
    today = datetime.date.today().isoformat()

    # Requirement 6.9: return early if no free periods
    free_periods = get_free_periods(student_id, today)
    if not free_periods:
        return {
            "has_free_period": False,
            "recommendations": [],
            "message": "No free periods found today.",
        }

    # Requirement 6.2: collect student context
    try:
        context = _get_student_context(student_id)
    except Exception:
        logger.exception("Failed to fetch student context for %s", student_id)
        context = {"profile": {}, "scores": [], "attendance_percentage": 0.0}

    recommendations = None

    # Requirement 6.3 / 6.4: call Gemini API
    try:
        if _gemini_client is None:
            raise RuntimeError("Gemini API key not configured")
        prompt = build_recommendation_prompt(context, free_periods)
        response = _gemini_client.models.generate_content(
            model=_MODEL_NAME,
            contents=prompt,
        )
        cleaned = _clean_gemini_response(response.text)
        parsed = json.loads(cleaned)
        recommendations = parsed.get("recommendations", [])
        if not isinstance(recommendations, list) or len(recommendations) == 0:
            raise ValueError("Empty or invalid recommendations list from Gemini")
    except Exception:
        # Requirement 6.7 / 15.1: silent fallback
        logger.warning(
            "Gemini API call failed for student %s; using fallback engine.", student_id
        )
        recommendations = None

    if recommendations is None:
        recommendations = fallback_recommendations(context)

    # Requirement 6.4: save to recommendations table
    try:
        _save_recommendations(student_id, recommendations)
    except Exception:
        logger.exception("Failed to save recommendations for student %s", student_id)

    # Requirement 13.2: notify student of new recommendations
    try:
        get_client().table("notifications").insert({
            "user_id": student_id,
            "title": "New Learning Recommendations",
            "message": f"You have {len(recommendations)} new personalized learning recommendation(s) for today.",
            "type": "recommendation",
            "is_read": False,
        }).execute()
    except Exception:
        logger.warning("Failed to insert recommendation notification for student %s", student_id)

    return {
        "has_free_period": True,
        "recommendations": recommendations,
        "message": f"Generated {len(recommendations)} recommendation(s) for today.",
    }


def chat_with_agent(student_id: str, question: str) -> dict:
    """Send a question to the Gemini AI agent with student context.

    Fetches the student's profile to build a context-aware prompt, then
    calls the Gemini API. Returns an error dict on any failure.

    Args:
        student_id: UUID of the student.
        question: The student's question string.

    Returns:
        Dict with keys:
            - success (bool)
            - answer (str)

    Requirements: 7.1, 7.2, 7.3
    """
    try:
        context = _get_student_context(student_id)
    except Exception:
        logger.exception("Failed to fetch student context for chat, student %s", student_id)
        context = {"profile": {}, "scores": [], "attendance_percentage": 0.0}

    try:
        if _gemini_client is None:
            raise RuntimeError("Gemini API key not configured")
        prompt = build_chat_prompt(context, question)
        response = _gemini_client.models.generate_content(
            model=_MODEL_NAME,
            contents=prompt,
        )
        return {"success": True, "answer": response.text.strip()}
    except Exception:
        # Requirement 7.3: return error dict on failure
        logger.warning("Gemini chat API call failed for student %s", student_id)
        return {
            "success": False,
            "answer": "Sorry, I couldn't process your question right now. Please try again later.",
        }


def generate_task_quiz(student_id: str, recommendation_id: int) -> dict:
    """Generate a 5-question MCQ quiz based on a specific recommendation.

    Args:
        student_id: UUID of the student.
        recommendation_id: ID of the recommendation to base the quiz on.

    Returns:
        Dict with "success" (bool), and either "quiz" (list) or "error" (str).
    """
    try:
        supabase = get_client()
        rec_resp = (
            supabase.table("recommendations")
            .select("title, description, subject")
            .eq("id", recommendation_id)
            .single()
            .execute()
        )
        rec = rec_resp.data
        if not rec:
            return {"success": False, "error": "Recommendation not found."}

        title = rec.get("title", "")
        desc = rec.get("description", "")
        subject = rec.get("subject", "General")

        prompt = f"""You are an educational quiz generator. Create a 5-question multiple-choice quiz based on the following learning task for the subject '{subject}':
Task Title: {title}
Task Description: {desc}

Rules:
1. Exactly 5 questions.
2. Each question has exactly 4 options (A, B, C, D).
3. One correct answer per question.
4. Return ONLY a valid JSON object.

Example Format:
{{
  "quiz": [
    {{
      "question": "What is...?",
      "options": ["A: choice", "B: choice", "C: choice", "D: choice"],
      "correct_answer": "A"
    }}
  ]
}}"""

        if _gemini_client is None:
            raise RuntimeError("Gemini API key not configured")

        response = _gemini_client.models.generate_content(
            model=_MODEL_NAME,
            contents=prompt,
        )
        cleaned = _clean_gemini_response(response.text)
        parsed = json.loads(cleaned)
        quiz = parsed.get("quiz", [])

        if not quiz or not isinstance(quiz, list):
            raise ValueError("Invalid quiz format received from AI.")

        return {"success": True, "quiz": quiz[:5], "subject": subject}

    except Exception as e:
        logger.exception("Quiz generation failed.")
        return {"success": False, "error": f"Failed to generate quiz: {str(e)}"}
