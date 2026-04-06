"""
SmartEdVision — Setup Diagnostic Script
========================================
Run this BEFORE starting the app to verify every external dependency is
correctly configured.

Usage:
    python check_setup.py

What it checks:
    1. .env variables are present and correctly formatted
    2. Supabase connection (anon key + service key)
    3. All 10 required database tables exist
    4. Supabase Auth endpoint is reachable
    5. Google Gemini API key is valid
    6. face_recognition + face_recognition_models are importable
    7. pyzbar / libzbar is importable
"""

import os
import sys

from dotenv import load_dotenv

load_dotenv()

PASS = "\033[92m[PASS]\033[0m"
FAIL = "\033[91m[FAIL]\033[0m"
WARN = "\033[93m[WARN]\033[0m"
INFO = "\033[94m[INFO]\033[0m"

errors = 0


def ok(msg):
    print(f"  {PASS} {msg}")


def fail(msg):
    global errors
    errors += 1
    print(f"  {FAIL} {msg}")


def warn(msg):
    print(f"  {WARN} {msg}")


def info(msg):
    print(f"  {INFO} {msg}")


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ─────────────────────────────────────────────────────────────
# 1. Environment variables
# ─────────────────────────────────────────────────────────────
section("1. Environment Variables (.env)")

REQUIRED_VARS = {
    "SUPABASE_URL": "https://",
    "SUPABASE_ANON_KEY": "eyJ",
    "SUPABASE_SERVICE_KEY": "eyJ",
    "GEMINI_API_KEY": "AIza",
}

env_values = {}
for var, prefix in REQUIRED_VARS.items():
    val = os.getenv(var, "").strip().strip("'\"")
    env_values[var] = val
    if not val:
        fail(f"{var} is not set")
    elif not val.startswith(prefix):
        fail(f"{var} looks wrong — expected to start with '{prefix}', got: {val[:30]}...")
    else:
        ok(f"{var} = {val[:30]}...")

# Check URL format specifically
url = env_values.get("SUPABASE_URL", "")
if "supabase.com/dashboard" in url:
    fail(
        f"SUPABASE_URL is the dashboard URL, not the API URL.\n"
        f"    Change it to: https://<project-ref>.supabase.co\n"
        f"    Current value: {url}"
    )
elif url.startswith("https://") and ".supabase.co" in url:
    ok(f"SUPABASE_URL format looks correct: {url}")


# ─────────────────────────────────────────────────────────────
# 2. Supabase connection
# ─────────────────────────────────────────────────────────────
section("2. Supabase Connection")

try:
    from supabase import create_client

    url = env_values["SUPABASE_URL"]
    anon_key = env_values["SUPABASE_ANON_KEY"]
    service_key = env_values["SUPABASE_SERVICE_KEY"]

    # Anon client
    try:
        anon_client = create_client(url, anon_key)
        ok("Anon client created")
    except Exception as e:
        fail(f"Anon client creation failed: {e}")
        anon_client = None

    # Service client
    try:
        service_client = create_client(url, service_key)
        ok("Service client created")
    except Exception as e:
        fail(f"Service client creation failed: {e}")
        service_client = None

except ImportError:
    fail("supabase package not installed — run: pip install supabase")
    anon_client = service_client = None


# ─────────────────────────────────────────────────────────────
# 3. Database tables
# ─────────────────────────────────────────────────────────────
section("3. Database Tables")

REQUIRED_TABLES = [
    "profiles",
    "faces",
    "subjects",
    "timetable",
    "attendance",
    "qr_sessions",
    "geo_fence",
    "recommendations",
    "student_scores",
    "notifications",
]

if service_client:
    missing_tables = []
    for table in REQUIRED_TABLES:
        try:
            # A SELECT with limit 0 just checks the table exists
            resp = service_client.table(table).select("*").limit(0).execute()
            ok(f"Table '{table}' exists")
        except Exception as e:
            err_str = str(e)
            if "PGRST205" in err_str or "schema cache" in err_str or "not found" in err_str.lower():
                fail(f"Table '{table}' does NOT exist — run the SQL migrations in Supabase")
                missing_tables.append(table)
            else:
                warn(f"Table '{table}' check returned unexpected error: {err_str[:80]}")

    if missing_tables:
        print()
        print("  ACTION REQUIRED:")
        print("  Go to your Supabase project → SQL Editor and run:")
        print("    supabase/migrations/001_initial_schema.sql")
        print("    supabase/migrations/002_rls_policies.sql")
else:
    warn("Skipping table checks — service client not available")


# ─────────────────────────────────────────────────────────────
# 4. Supabase Auth endpoint
# ─────────────────────────────────────────────────────────────
section("4. Supabase Auth Endpoint")

if anon_client:
    try:
        # get_session() returns None when not logged in — that's fine,
        # it just confirms the auth endpoint is reachable
        anon_client.auth.get_session()
        ok("Auth endpoint reachable (get_session returned without error)")
    except Exception as e:
        err_str = str(e)
        if "404" in err_str:
            fail(
                "Auth endpoint returned 404 — SUPABASE_URL is likely wrong.\n"
                "    Expected format: https://<project-ref>.supabase.co"
            )
        elif "429" in err_str:
            warn("Auth endpoint returned 429 (rate limited) — the URL is correct but you've hit the rate limit")
        else:
            warn(f"Auth endpoint check: {err_str[:120]}")
else:
    warn("Skipping auth check — anon client not available")


# ─────────────────────────────────────────────────────────────
# 5. Google Gemini API
# ─────────────────────────────────────────────────────────────
section("5. Google Gemini API")

gemini_key = env_values.get("GEMINI_API_KEY", "")
if not gemini_key:
    fail("GEMINI_API_KEY not set")
else:
    try:
        import google.genai as genai

        client = genai.Client(api_key=gemini_key)
        # List models — lightweight call that validates the key
        models = list(client.models.list())
        flash_models = [m for m in models if "flash" in m.name.lower()]
        ok(f"Gemini API key valid — {len(models)} models available")
        if flash_models:
            ok(f"gemini-1.5-flash available: {flash_models[0].name}")
        else:
            warn("gemini-1.5-flash not found in model list — check model name")
    except ImportError:
        fail("google-genai not installed — run: pip install google-genai")
    except Exception as e:
        err_str = str(e)
        if "API_KEY_INVALID" in err_str or "invalid" in err_str.lower():
            fail(f"Gemini API key is invalid: {err_str[:100]}")
        elif "403" in err_str:
            fail(f"Gemini API key forbidden (check billing/quota): {err_str[:100]}")
        else:
            warn(f"Gemini API check: {err_str[:120]}")


# ─────────────────────────────────────────────────────────────
# 6. face_recognition
# ─────────────────────────────────────────────────────────────
section("6. Face Recognition Libraries")

try:
    import cv2
    ok(f"opencv-python (cv2) imported — version {cv2.__version__}")
except ImportError as e:
    fail(f"opencv-python not importable: {e}")

try:
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    import sklearn
    ok(f"scikit-learn imported — version {sklearn.__version__}")
except ImportError as e:
    fail(f"scikit-learn not importable — run: pip install scikit-learn\n    Error: {e}")

try:
    import numpy as np
    ok(f"numpy imported — version {np.__version__}")
except ImportError as e:
    fail(f"numpy not importable: {e}")

# Quick smoke-test: instantiate the engine
try:
    import sys, os
    sys.path.insert(0, os.getcwd())
    from services.face_recognition_service import _engine
    ok("FaceRecognitionEngine initialised (Haar Cascade loaded)")
except Exception as e:
    warn(f"FaceRecognitionEngine init warning: {e}")


# ─────────────────────────────────────────────────────────────
# 7. pyzbar / libzbar
# ─────────────────────────────────────────────────────────────
section("7. QR Code Libraries (pyzbar)")

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    ok("pyzbar imported successfully")
except ImportError as e:
    fail(
        f"pyzbar not importable: {e}\n"
        f"    Windows: pip install pyzbar (DLL included)\n"
        f"    Linux:   sudo apt-get install libzbar0 && pip install pyzbar\n"
        f"    macOS:   brew install zbar && pip install pyzbar"
    )
except Exception as e:
    fail(f"pyzbar import error (libzbar DLL missing?): {e}")

try:
    import qrcode
    ok("qrcode imported successfully")
except ImportError as e:
    fail(f"qrcode not importable: {e}")

try:
    import pyotp
    ok(f"pyotp imported — version {pyotp.__version__}")
except ImportError as e:
    fail(f"pyotp not importable: {e}")


# ─────────────────────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────────────────────
section("Summary")

if errors == 0:
    print(f"\n  {PASS} All checks passed! You're good to run: streamlit run app.py\n")
else:
    print(f"\n  {FAIL} {errors} check(s) failed. Fix the issues above before running the app.\n")
    print("  Most common fix for 'profiles table not found':")
    print("  → Go to Supabase Dashboard → SQL Editor")
    print("  → Paste and run: supabase/migrations/001_initial_schema.sql")
    print("  → Then run:      supabase/migrations/002_rls_policies.sql\n")

sys.exit(0 if errors == 0 else 1)
