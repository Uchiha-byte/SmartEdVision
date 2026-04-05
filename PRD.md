


# SmartEdVision — Product Requirements Document (PRD)

---

## 1. Executive Summary

| Field | Detail |
|---|---|
| **Product Name** | SmartEdVision: AI-Powered Attendance & Productivity System |
| **Type** | Final Year Project — Full Stack Web Application |
| **Core Problem** | Manual attendance is slow, proxy-prone; student free periods are wasted |
| **Solution** | Face Recognition + Geo-fencing for secure attendance; Google Gemini AI Agent for personalized productivity recommendations during free periods |
| **Target Users** | Students, Teachers, Administrators in colleges/universities |

---

## 2. Problem Statement (Why This Project Exists)

```
Problem 1: Attendance Fraud
├── Manual roll calls waste 5-10 mins per class
├── RFID/QR codes can be shared → proxy attendance
├── No system verifies BOTH identity AND physical location
└── Result: Unreliable records, wasted teaching time

Problem 2: Wasted Free Periods
├── Students have 2-4 free periods daily
├── No guidance on what to do during idle time
├── Existing LMS platforms don't integrate with institutional schedules
└── Result: Missed learning opportunities, low productivity

Problem 3: No Unified System
├── Attendance systems and learning tools exist separately
├── Teachers lack real-time analytics
├── Admins have no centralized monitoring
└── Result: Fragmented, inefficient academic management
```

**SmartEdVision solves all three problems in one platform.**

---

## 3. Tech Stack

### 3.1 Final Tech Stack Table

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend** | React.js + Vite | Interactive web UI with role-based dashboards |
| **Styling** | TailwindCSS | Fast, responsive, modern UI design |
| **Charts** | Recharts / Chart.js | Attendance trends, analytics visualization |
| **Camera** | `react-webcam` + MediaDevices API | Capture student face for recognition |
| **QR Scanner** | `html5-qrcode` | Scan dynamic QR codes for backup attendance |
| **Backend** | Python + FastAPI | REST API server, business logic, ML integration |
| **Database** | PostgreSQL via **Supabase** (local) | Store all data — users, attendance, timetable, recommendations |
| **Authentication** | **Supabase Auth** | Email/password signup, login, session management, role-based access |
| **Face Recognition** | `face_recognition` + `OpenCV` | Detect and identify student faces |
| **Geo-Fencing** | `geopy` | Validate student is within campus boundaries |
| **QR Code** | `qrcode` + `pyotp` | Generate time-limited, dynamic QR codes |
| **AI Agent** | **Google Gemini API** (free tier) | Personalized learning recommendations via direct LLM query |
| **Data Handling** | `pandas` | Data manipulation for reports and analytics |
| **PDF Reports** | `reportlab` or `fpdf` | Generate downloadable attendance reports |
| **Excel Reports** | `openpyxl` | Export attendance data as Excel files |
| **Visualization** | `matplotlib` / `plotly` | Server-side chart generation for reports |

### 3.2 Why This Stack Works for FYP

```
✅ Supabase Auth    → No need to build login/signup from scratch
✅ Supabase DB      → Free PostgreSQL with dashboard, no manual DB setup
✅ Gemini API       → Free tier available, no cost for demo
✅ FastAPI          → Auto-generates API docs (Swagger UI) — impressive in viva
✅ React + Tailwind → Modern, professional-looking UI
✅ face_recognition → Works offline, no API cost
✅ Everything local → No cloud deployment needed for demo
```

### 3.3 Supabase Setup (Local)

Supabase can run locally using Supabase CLI or you can use the **free cloud tier** (which gives you a hosted PostgreSQL database + Auth for free).

**Option A — Supabase Cloud (Recommended for simplicity):**
- Go to [supabase.com](https://supabase.com)
- Create a free project
- Get your `SUPABASE_URL` and `SUPABASE_KEY`
- Use `supabase-py` Python client in FastAPI

**Option B — Supabase Local (via CLI):**
```bash
npx supabase init
npx supabase start
```
This starts a local PostgreSQL + Auth + API server on your machine.

---

## 4. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER (Browser)                          │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              REACT.JS FRONTEND (Vite)                     │   │
│  │                                                           │   │
│  │  ┌─────────┐  ┌──────────┐  ┌────────────┐  ┌─────────┐│   │
│  │  │  Login   │  │  Camera  │  │  Dashboard │  │  AI     ││   │
│  │  │  Page    │  │  Capture │  │  (Charts)  │  │  Tasks  ││   │
│  │  └────┬────┘  └────┬─────┘  └─────┬──────┘  └────┬────┘│   │
│  │       │             │              │               │      │   │
│  └───────┼─────────────┼──────────────┼───────────────┼──────┘   │
│          │             │              │               │           │
│          ▼             ▼              ▼               ▼           │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │                   SUPABASE AUTH                            │   │
│  │          (Login / Signup / Session / Roles)                │   │
│  └───────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                    HTTP API Calls (REST)
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FASTAPI BACKEND (Python)                     │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐    │
│  │  Attendance   │  │  Geo-Fence   │  │  AI Recommendation │    │
│  │  Service      │  │  Service     │  │  Service           │    │
│  │              │  │              │  │                    │    │
│  │ face_recog   │  │  geopy       │  │  Google Gemini API │    │
│  │ + OpenCV     │  │  distance    │  │  (direct query)    │    │
│  │ + QR backup  │  │  check       │  │                    │    │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────────┘    │
│         │                 │                    │                 │
│         └─────────────────┼────────────────────┘                │
│                           │                                     │
│                           ▼                                     │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                 SUPABASE CLIENT (supabase-py)              │  │
│  │            Reads/Writes to PostgreSQL Database             │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                  SUPABASE (PostgreSQL Database)                   │
│                                                                  │
│  ┌──────────┐ ┌────────────┐ ┌───────────┐ ┌────────────────┐  │
│  │  users   │ │ attendance │ │ timetable │ │ recommendations│  │
│  └──────────┘ └────────────┘ └───────────┘ └────────────────┘  │
│  ┌──────────┐ ┌────────────┐ ┌───────────┐                     │
│  │  faces   │ │ qr_sessions│ │ geo_fence │                     │
│  └──────────┘ └────────────┘ └───────────┘                     │
└─────────────────────────────────────────────────────────────────┘
```

### How It All Connects

```
1. Student opens React app in browser
2. Supabase Auth handles login (email + password)
3. Student clicks "Mark Attendance"
4. React captures photo via webcam → sends base64 image to FastAPI
5. FastAPI runs face_recognition → identifies student
6. FastAPI checks geo-fence via geopy → validates campus presence
7. FastAPI saves attendance record to Supabase PostgreSQL
8. Student navigates to "AI Tasks" page
9. React calls FastAPI → FastAPI queries Google Gemini API
10. Gemini returns personalized task → displayed on React UI
11. Teacher logs in → sees attendance dashboard with charts
```

---

## 5. Detailed Feature Specification

### 5.1 Module 1: Authentication (Supabase Auth)

**What it does:**
- User registration (email + password)
- User login with session management
- Role-based access (student / teacher / admin)
- Password reset functionality
- Session persistence (stay logged in)

**How Supabase Auth works:**

```
Frontend (React):
┌──────────────────────────────────────────┐
│  import { createClient } from            │
│  '@supabase/supabase-js'                 │
│                                          │
│  const supabase = createClient(          │
│    SUPABASE_URL, SUPABASE_ANON_KEY       │
│  )                                       │
│                                          │
│  // Sign Up                              │
│  supabase.auth.signUp({                  │
│    email: 'student@college.edu',         │
│    password: 'password123',              │
│    options: {                            │
│      data: {                             │
│        full_name: 'John Doe',            │
│        role: 'student',                  │
│        department: 'CSE',                │
│        semester: 6                       │
│      }                                   │
│    }                                     │
│  })                                      │
│                                          │
│  // Login                                │
│  supabase.auth.signInWithPassword({      │
│    email: '...', password: '...'         │
│  })                                      │
│                                          │
│  // Get current user                     │
│  supabase.auth.getUser()                 │
│                                          │
│  // Logout                               │
│  supabase.auth.signOut()                 │
└──────────────────────────────────────────┘
```

**Backend (FastAPI) — Verify Supabase session:**

```python
# Verify the Supabase access token sent from frontend
from supabase import create_client

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

async def get_current_user(access_token: str):
    user = supabase.auth.get_user(access_token)
    return user
```

**Role Assignment:**
- After signup, user role is stored in `user_metadata` via Supabase
- Frontend checks role and renders appropriate dashboard
- Backend validates role before allowing access to endpoints

**User Roles & Permissions:**

| Action | Student | Teacher | Admin |
|---|:---:|:---:|:---:|
| Mark own attendance | ✅ | ❌ | ❌ |
| View own attendance | ✅ | ❌ | ❌ |
| View AI recommendations | ✅ | ❌ | ❌ |
| View class attendance | ❌ | ✅ | ✅ |
| Generate QR for class | ❌ | ✅ | ❌ |
| Download reports | ❌ | ✅ | ✅ |
| Manage users | ❌ | ❌ | ✅ |
| Configure geo-fence | ❌ | ❌ | ✅ |
| View system analytics | ❌ | ❌ | ✅ |

---

### 5.2 Module 2: Face Recognition Attendance

**What it does:**
- Student faces webcam → system identifies them → marks attendance
- Real-time processing with < 3 second recognition time
- Stores face encodings in database during enrollment

**Complete Flow:**

```
ENROLLMENT (One-time setup):
┌──────────────────────────────────────────────────┐
│ 1. Student logs in                                │
│ 2. Goes to "Enroll Face" page                     │
│ 3. Webcam captures 3-5 photos                     │
│ 4. Photos sent to FastAPI as base64               │
│ 5. face_recognition generates 128-d encoding      │
│ 6. Encoding stored in Supabase "faces" table      │
│ 7. Student is now registered for face attendance   │
└──────────────────────────────────────────────────┘

ATTENDANCE MARKING (Daily):
┌──────────────────────────────────────────────────┐
│ 1. Student clicks "Mark Attendance"               │
│ 2. Webcam activates, captures single frame        │
│ 3. Image sent to FastAPI as base64                │
│ 4. FastAPI loads all known encodings from DB       │
│ 5. face_recognition compares captured face         │
│    against all known encodings                     │
│ 6. If distance < 0.6 → MATCH FOUND               │
│ 7. System checks geo-fence (location validation)  │
│ 8. If within campus → Attendance marked "Present"  │
│ 9. Record saved: student_id, date, time, method    │
│ 10. Success message shown to student              │
└──────────────────────────────────────────────────┘

FAILURE HANDLING:
┌──────────────────────────────────────────────────┐
│ • No face detected → "Please position your face" │
│ • Multiple faces → "Only one person at a time"    │
│ • No match found → "Face not recognized.          │
│   Use QR backup."                                 │
│ • Already marked today → "Attendance already      │
│   recorded for this class"                        │
│ • Outside geo-fence → "You are not on campus"     │
└──────────────────────────────────────────────────┘
```

**Implementation (Python):**

```python
# backend/services/face_recognition_service.py

import face_recognition
import numpy as np
import base64
from io import BytesIO
from PIL import Image

class FaceRecognitionService:
    
    def __init__(self, supabase_client):
        self.supabase = supabase_client
        self.THRESHOLD = 0.6  # Lower = stricter matching

    def decode_base64_image(self, base64_string: str) -> np.ndarray:
        """Convert base64 string from webcam to numpy array"""
        # Remove header if present (data:image/jpeg;base64,...)
        if "," in base64_string:
            base64_string = base64_string.split(",")[1]
        
        image_data = base64.b64decode(base64_string)
        image = Image.open(BytesIO(image_data)).convert("RGB")
        return np.array(image)

    def enroll_face(self, user_id: str, base64_images: list):
        """
        Register student face.
        Takes multiple images for better accuracy.
        """
        encodings = []
        
        for img_b64 in base64_images:
            image_array = self.decode_base64_image(img_b64)
            face_locations = face_recognition.face_locations(image_array)
            
            if len(face_locations) != 1:
                continue  # Skip if no face or multiple faces
            
            encoding = face_recognition.face_encodings(
                image_array, face_locations
            )[0]
            encodings.append(encoding)
        
        if not encodings:
            return {"success": False, "error": "No valid face detected"}
        
        # Average the encodings for better representation
        avg_encoding = np.mean(encodings, axis=0)
        
        # Store in Supabase
        self.supabase.table("faces").insert({
            "user_id": user_id,
            "encoding": avg_encoding.tolist()  # Store as JSON array
        }).execute()
        
        return {"success": True, "message": "Face enrolled successfully"}

    def recognize_face(self, base64_image: str):
        """
        Identify a student from a webcam capture.
        Returns user_id and confidence if match found.
        """
        # Decode the captured image
        image_array = self.decode_base64_image(base64_image)
        
        # Detect faces in the image
        face_locations = face_recognition.face_locations(image_array)
        
        if len(face_locations) == 0:
            return {
                "match": False,
                "error": "no_face_detected",
                "message": "No face found in the image. Please try again."
            }
        
        if len(face_locations) > 1:
            return {
                "match": False,
                "error": "multiple_faces",
                "message": "Multiple faces detected. Only one student at a time."
            }
        
        # Generate encoding for the captured face
        captured_encoding = face_recognition.face_encodings(
            image_array, face_locations
        )[0]
        
        # Load all known encodings from database
        result = self.supabase.table("faces").select("*").execute()
        known_faces = result.data
        
        if not known_faces:
            return {
                "match": False,
                "error": "no_enrolled_faces",
                "message": "No faces enrolled in the system yet."
            }
        
        # Compare against all known faces
        best_match = None
        best_distance = float("inf")
        
        for face_record in known_faces:
            known_encoding = np.array(face_record["encoding"])
            distance = face_recognition.face_distance(
                [known_encoding], captured_encoding
            )[0]
            
            if distance < best_distance:
                best_distance = distance
                best_match = face_record
        
        # Check if the best match is within threshold
        if best_distance < self.THRESHOLD:
            confidence = round((1 - best_distance) * 100, 2)
            return {
                "match": True,
                "user_id": best_match["user_id"],
                "confidence": confidence,
                "distance": round(best_distance, 4)
            }
        else:
            return {
                "match": False,
                "error": "no_match",
                "message": "Face not recognized. Please use QR backup.",
                "best_distance": round(best_distance, 4)
            }
```

---

### 5.3 Module 3: QR Code Backup Attendance

**What it does:**
- When face recognition fails, teacher generates a time-limited QR code
- Student scans it within the geo-fence to mark attendance
- QR code expires after 60 seconds to prevent sharing

**Complete Flow:**

```
TEACHER SIDE:
┌──────────────────────────────────────────────────┐
│ 1. Teacher logs in → goes to class dashboard      │
│ 2. Clicks "Generate QR for Attendance"            │
│ 3. Selects subject and class period               │
│ 4. FastAPI generates a unique token using pyotp   │
│ 5. QR code is generated with:                     │
│    - session_id                                   │
│    - subject_id                                   │
│    - timestamp                                    │
│    - TOTP (time-based one-time password)          │
│ 6. QR displayed on teacher's screen               │
│ 7. QR auto-expires after 60 seconds               │
│ 8. Teacher can regenerate if needed               │
└──────────────────────────────────────────────────┘

STUDENT SIDE:
┌──────────────────────────────────────────────────┐
│ 1. Student clicks "Scan QR" on their device       │
│ 2. Camera opens → scans QR code from teacher      │
│ 3. QR data sent to FastAPI                        │
│ 4. FastAPI validates:                             │
│    a. TOTP token not expired (< 60 sec)           │
│    b. Session exists and is active                │
│    c. Student hasn't already marked attendance    │
│    d. Student location within geo-fence           │
│ 5. If all valid → Attendance marked               │
│ 6. If expired → "QR expired, ask teacher to       │
│    regenerate"                                    │
└──────────────────────────────────────────────────┘
```

**Implementation:**

```python
# backend/services/qr_service.py

import qrcode
import pyotp
import json
import io
import base64
from datetime import datetime, timedelta

class QRService:
    
    def __init__(self, supabase_client):
        self.supabase = supabase_client
        self.secret = pyotp.random_base32()
        self.totp = pyotp.TOTP(self.secret, interval=60)  # 60 sec expiry
    
    def generate_qr(self, teacher_id: str, subject_id: int, 
                     timetable_id: int):
        """Teacher generates QR for a class session"""
        
        token = self.totp.now()
        session_id = f"{subject_id}_{timetable_id}_{datetime.now().strftime('%Y%m%d%H%M')}"
        
        qr_data = {
            "session_id": session_id,
            "subject_id": subject_id,
            "timetable_id": timetable_id,
            "token": token,
            "generated_at": datetime.now().isoformat()
        }
        
        # Save session to database
        self.supabase.table("qr_sessions").insert({
            "session_id": session_id,
            "teacher_id": teacher_id,
            "subject_id": subject_id,
            "timetable_id": timetable_id,
            "token": token,
            "created_at": datetime.now().isoformat(),
            "expires_at": (datetime.now() + timedelta(seconds=60)).isoformat(),
            "is_active": True
        }).execute()
        
        # Generate QR image
        qr = qrcode.make(json.dumps(qr_data))
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        qr_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        return {
            "qr_image": f"data:image/png;base64,{qr_base64}",
            "session_id": session_id,
            "expires_in": 60
        }
    
    def validate_qr(self, qr_data: dict, student_id: str):
        """Validate scanned QR data"""
        
        # Check if token is still valid (within 60 sec window)
        if not self.totp.verify(qr_data["token"], valid_window=1):
            return {"valid": False, "error": "QR code has expired"}
        
        # Check session exists
        result = self.supabase.table("qr_sessions").select("*").eq(
            "session_id", qr_data["session_id"]
        ).eq("is_active", True).execute()
        
        if not result.data:
            return {"valid": False, "error": "Invalid or inactive session"}
        
        # Check if student already marked
        existing = self.supabase.table("attendance").select("*").eq(
            "student_id", student_id
        ).eq("date", datetime.now().strftime("%Y-%m-%d")).eq(
            "subject_id", qr_data["subject_id"]
        ).execute()
        
        if existing.data:
            return {"valid": False, "error": "Attendance already marked"}
        
        return {"valid": True, "session": result.data[0]}
```

---

### 5.4 Module 4: Geo-Fencing

**What it does:**
- Validates that the student is physically within campus boundaries
- Uses simple distance calculation between student GPS and campus center
- Prevents remote/proxy attendance

**How Location is Obtained:**

```
Browser (React Frontend):
┌──────────────────────────────────────────┐
│  navigator.geolocation.getCurrentPosition│
│  (                                       │
│    (position) => {                       │
│      const lat = position.coords.lat     │
│      const lng = position.coords.lng     │
│      // Send to FastAPI along with       │
│      // attendance request               │
│    }                                     │
│  )                                       │
└──────────────────────────────────────────┘
```

**Implementation:**

```python
# backend/services/geofence_service.py

from geopy.distance import geodesic

class GeofenceService:
    
    def __init__(self, supabase_client):
        self.supabase = supabase_client
    
    def get_campus_config(self):
        """Fetch geo-fence config from database"""
        result = self.supabase.table("geo_fence").select("*").eq(
            "is_active", True
        ).execute()
        return result.data
    
    def validate_location(self, student_lat: float, 
                          student_lng: float) -> dict:
        """
        Check if student coordinates fall within 
        any active campus geo-fence
        """
        fences = self.get_campus_config()
        
        if not fences:
            # If no geo-fence configured, skip validation
            return {
                "valid": True,
                "message": "No geo-fence configured. Skipping check."
            }
        
        student_location = (student_lat, student_lng)
        
        for fence in fences:
            campus_center = (
                fence["center_latitude"],
                fence["center_longitude"]
            )
            campus_radius = fence["radius_meters"]
            
            distance = geodesic(campus_center, student_location).meters
            
            if distance <= campus_radius:
                return {
                    "valid": True,
                    "campus_name": fence["name"],
                    "distance_from_center": round(distance, 2),
                    "allowed_radius": campus_radius
                }
        
        # Student is outside all geo-fences
        nearest_distance = min(
            geodesic(
                (f["center_latitude"], f["center_longitude"]),
                student_location
            ).meters for f in fences
        )
        
        return {
            "valid": False,
            "error": "outside_campus",
            "message": f"You are {round(nearest_distance)}m away from campus. "
                       f"Attendance can only be marked on campus.",
            "nearest_distance": round(nearest_distance, 2)
        }
```

---

### 5.5 Module 5: AI Smart Curriculum Agent (Google Gemini)

**What it does:**
- Detects free periods from student's timetable
- Sends a structured prompt to Google Gemini API with student context
- Gemini returns personalized recommendations
- No complex ML pipeline — just a direct API call with a smart prompt

**Why Gemini (Free Tier):**
- Google provides `gemini-1.5-flash` model with a generous free tier
- 15 requests per minute, 1 million tokens per day (free)
- No credit card needed for free tier
- Simple Python SDK: `google-generativeai`

**Complete Flow:**

```
┌──────────────────────────────────────────────────────┐
│ 1. Student opens "AI Tasks" page                      │
│ 2. React calls FastAPI: GET /api/recommendations      │
│ 3. FastAPI fetches from Supabase:                     │
│    - Student's timetable → finds free periods         │
│    - Student's scores → finds weak subjects           │
│    - Student's profile → interests, career goal       │
│    - Student's past recommendations → avoid repeats   │
│ 4. FastAPI builds a structured PROMPT with all data   │
│ 5. Prompt sent to Google Gemini API                   │
│ 6. Gemini returns JSON with 3-5 recommendations      │
│ 7. FastAPI saves recommendations to database          │
│ 8. FastAPI returns recommendations to React           │
│ 9. Student sees personalized tasks on their dashboard │
│ 10. Student can mark tasks as "Completed" or "Skip"   │
└──────────────────────────────────────────────────────┘
```

**The Prompt Engineering (Critical Part):**

```python
# backend/services/ai_agent.py

import google.generativeai as genai
import json
from datetime import datetime

class AIAgent:
    
    def __init__(self, supabase_client, gemini_api_key: str):
        self.supabase = supabase_client
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel("gemini-1.5-flash")
    
    def get_free_periods(self, student_id: str, date: str):
        """Detect free periods from timetable"""
        
        day_of_week = datetime.strptime(date, "%Y-%m-%d").strftime("%A")
        
        # Fetch student's section/semester
        student = self.supabase.table("profiles").select("*").eq(
            "id", student_id
        ).single().execute()
        
        # Fetch timetable for that day
        timetable = self.supabase.table("timetable").select("*").eq(
            "section", student.data["section"]
        ).eq("day", day_of_week).order("start_time").execute()
        
        scheduled_slots = timetable.data
        
        # Institution hours: 9:00 AM to 5:00 PM
        all_hours = []
        for hour in range(9, 17):
            slot_start = f"{hour:02d}:00"
            slot_end = f"{hour+1:02d}:00"
            
            is_free = True
            for scheduled in scheduled_slots:
                if scheduled["start_time"] <= slot_start < scheduled["end_time"]:
                    is_free = False
                    break
            
            if is_free:
                all_hours.append({
                    "start": slot_start,
                    "end": slot_end,
                    "duration_minutes": 60
                })
        
        return all_hours
    
    def get_student_context(self, student_id: str):
        """Gather all relevant student data for the prompt"""
        
        # Profile
        profile = self.supabase.table("profiles").select("*").eq(
            "id", student_id
        ).single().execute()
        
        # Scores
        scores = self.supabase.table("student_scores").select(
            "*, subjects(name)"
        ).eq("student_id", student_id).execute()
        
        # Attendance percentage
        attendance = self.supabase.table("attendance").select("*").eq(
            "student_id", student_id
        ).execute()
        
        total = len(attendance.data) if attendance.data else 0
        present = len([a for a in (attendance.data or []) 
                       if a["status"] == "Present"])
        att_percentage = round((present / total * 100), 1) if total > 0 else 0
        
        # Format scores for prompt
        score_summary = []
        for s in (scores.data or []):
            percentage = round(s["score"] / s["max_score"] * 100, 1)
            score_summary.append({
                "subject": s["subjects"]["name"],
                "score_percentage": percentage,
                "assessment_type": s["assessment_type"]
            })
        
        return {
            "name": profile.data.get("full_name", "Student"),
            "semester": profile.data.get("semester"),
            "department": profile.data.get("department"),
            "interests": profile.data.get("interests", []),
            "career_goal": profile.data.get("career_goal", "Not specified"),
            "learning_style": profile.data.get("learning_style", "visual"),
            "attendance_percentage": att_percentage,
            "scores": score_summary
        }
    
    def generate_recommendations(self, student_id: str):
        """
        Core function: Build prompt → Query Gemini → Return tasks
        """
        
        # Gather context
        context = self.get_student_context(student_id)
        free_periods = self.get_free_periods(
            student_id, 
            datetime.now().strftime("%Y-%m-%d")
        )
        
        if not free_periods:
            return {
                "has_free_period": False,
                "message": "No free periods found today.",
                "recommendations": []
            }
        
        # Build the prompt
        prompt = f"""
You are an AI academic advisor for a college student. 
Based on the student's profile and academic data below, 
suggest exactly 5 personalized learning tasks they can do 
during their free period.

STUDENT PROFILE:
- Name: {context['name']}
- Department: {context['department']}
- Semester: {context['semester']}
- Interests: {', '.join(context['interests']) if context['interests'] else 'General'}
- Career Goal: {context['career_goal']}
- Learning Style: {context['learning_style']}
- Attendance: {context['attendance_percentage']}%

ACADEMIC SCORES:
{json.dumps(context['scores'], indent=2)}

FREE PERIODS TODAY:
{json.dumps(free_periods, indent=2)}

INSTRUCTIONS:
1. Prioritize weak subjects (score < 60%) for revision
2. Include at least one task related to their career goal
3. Include at least one quick task (< 15 minutes)
4. Make tasks specific and actionable (not vague)
5. Vary task types: revision, quiz, coding, reading, skill-building

RESPOND IN THIS EXACT JSON FORMAT ONLY (no extra text):
{{
  "recommendations": [
    {{
      "title": "Short task title",
      "description": "Detailed description of what to do",
      "type": "revision | quiz | coding | reading | skill_building",
      "subject": "Subject name or General",
      "estimated_minutes": 15,
      "priority": "high | medium | low",
      "reason": "Why this task is recommended"
    }}
  ]
}}
"""
        
        # Call Gemini API
        try:
            response = self.model.generate_content(prompt)
            response_text = response.text
            
            # Clean response (remove markdown code blocks if present)
            response_text = response_text.strip()
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
            
            result = json.loads(response_text)
            
            # Save recommendations to database
            for rec in result.get("recommendations", []):
                self.supabase.table("recommendations").insert({
                    "student_id": student_id,
                    "title": rec["title"],
                    "description": rec["description"],
                    "type": rec["type"],
                    "subject": rec["subject"],
                    "estimated_minutes": rec["estimated_minutes"],
                    "priority": rec["priority"],
                    "reason": rec["reason"],
                    "status": "pending",
                    "generated_at": datetime.now().isoformat()
                }).execute()
            
            return {
                "has_free_period": True,
                "free_periods": free_periods,
                "recommendations": result["recommendations"]
            }
            
        except Exception as e:
            # Fallback: Return basic rule-based recommendations
            return self._fallback_recommendations(context)
    
    def _fallback_recommendations(self, context: dict):
        """Simple rule-based fallback if Gemini fails"""
        
        recommendations = []
        
        for score in context.get("scores", []):
            if score["score_percentage"] < 60:
                recommendations.append({
                    "title": f"Revise {score['subject']}",
                    "description": f"Your score is {score['score_percentage']}%. "
                                   f"Review key concepts and practice problems.",
                    "type": "revision",
                    "subject": score["subject"],
                    "estimated_minutes": 30,
                    "priority": "high",
                    "reason": "Low score needs improvement"
                })
        
        if not recommendations:
            recommendations.append({
                "title": "General Reading",
                "description": "Read a chapter from your current semester syllabus.",
                "type": "reading",
                "subject": "General",
                "estimated_minutes": 20,
                "priority": "medium",
                "reason": "Stay ahead in your coursework"
            })
        
        return {
            "has_free_period": True,
            "recommendations": recommendations[:5]
        }
    
    def chat_with_agent(self, student_id: str, question: str):
        """
        Direct chat: Student asks a question, Gemini responds.
        Useful for doubts, study tips, career guidance.
        """
        
        context = self.get_student_context(student_id)
        
        prompt = f"""
You are a helpful academic advisor for a college student.

STUDENT CONTEXT:
- Department: {context['department']}, Semester: {context['semester']}
- Interests: {', '.join(context['interests']) if context['interests'] else 'General'}
- Career Goal: {context['career_goal']}

STUDENT'S QUESTION:
{question}

Provide a helpful, concise, and encouraging response. 
If the question is about academics, give specific actionable advice.
If the question is about career, relate it to their department and interests.
Keep the response under 200 words.
"""
        
        try:
            response = self.model.generate_content(prompt)
            return {
                "success": True,
                "answer": response.text
            }
        except Exception as e:
            return {
                "success": False,
                "answer": "Sorry, I couldn't process your question right now. "
                          "Please try again later.",
                "error": str(e)
            }
```

---

### 5.6 Module 6: Role-Based Dashboards

**Student Dashboard:**

```
┌──────────────────────────────────────────────────────────────┐
│  SmartEdVision                          Welcome, John Doe 👋  │
├──────────┬───────────────────────────────────────────────────┤
│          │                                                    │
│ SIDEBAR  │  📊 YOUR ATTENDANCE                               │
│          │  ┌─────────────────────────────────────────────┐   │
│ 🏠 Home  │  │  Overall: 85%  ████████████░░  (68/80)     │   │
│ 📸 Mark  │  │                                             │   │
│ 📋 History│  │  This Week:                                │   │
│ 🤖 AI    │  │  Mon ✅  Tue ✅  Wed ❌  Thu ✅  Fri ⏳    │   │
│ 💬 Chat  │  └─────────────────────────────────────────────┘   │
│ 👤 Profile│                                                   │
│          │  🤖 AI RECOMMENDED TASKS                           │
│          │  ┌─────────────────────────────────────────────┐   │
│          │  │  🔴 HIGH: Revise DBMS - Normalization       │   │
│          │  │     Your score: 42%. Practice 3NF problems. │   │
│          │  │     ⏱️ 30 min  [Start] [Skip]                │   │
│          │  │                                             │   │
│          │  │  🟡 MED: Coding Challenge - Arrays          │   │
│          │  │     Solve 2 easy array problems.            │   │
│          │  │     ⏱️ 20 min  [Start] [Skip]                │   │
│          │  │                                             │   │
│          │  │  🟢 LOW: Watch video on Cloud Computing     │   │
│          │  │     Relates to your career goal: DevOps     │   │
│          │  │     ⏱️ 15 min  [Start] [Skip]                │   │
│          │  └─────────────────────────────────────────────┘   │
│          │                                                    │
│          │  📅 TODAY'S SCHEDULE                               │
│          │  09:00-10:00  Data Structures      Room 301       │
│          │  10:00-11:00  🟢 FREE PERIOD                      │
│          │  11:00-12:00  Computer Networks     Room 205       │
│          │  12:00-01:00  Lunch Break                         │
│          │  01:00-02:00  🟢 FREE PERIOD                      │
│          │  02:00-03:00  DBMS Lab              Lab 102       │
└──────────┴───────────────────────────────────────────────────┘
```

**Teacher Dashboard:**

```
┌──────────────────────────────────────────────────────────────┐
│  SmartEdVision                     Welcome, Prof. Smith 👋    │
├──────────┬───────────────────────────────────────────────────┤
│          │                                                    │
│ SIDEBAR  │  📊 TODAY'S CLASS ATTENDANCE                      │
│          │  Subject: Data Structures | Section: CSE-A         │
│ 🏠 Home  │                                                    │
│ 📊 Classes│  ┌─────────────────────────────────────────────┐  │
│ 🔲 QR Gen │  │  Present: 52/60 (86.7%)                    │  │
│ 📋 Reports│  │                                             │  │
│ 👤 Profile│  │  ██████████████████░░░  86.7%               │  │
│          │  └─────────────────────────────────────────────┘   │
│          │                                                    │
│          │  📋 STUDENT LIST                                   │
│          │  ┌──────────────────────────────────────────────┐  │
│          │  │ #  Name          Status   Method    Time     │  │
│          │  │ 1  John Doe      ✅ Present Face    09:02   │  │
│          │  │ 2  Jane Smith    ✅ Present QR      09:05   │  │
│          │  │ 3  Bob Wilson    ❌ Absent  --      --      │  │
│          │  │ 4  Alice Brown   ✅ Present Face    09:01   │  │
│          │  │ ...                                          │  │
│          │  └──────────────────────────────────────────────┘  │
│          │                                                    │
│          │  [📥 Download PDF] [📥 Download Excel]             │
│          │  [🔲 Generate QR Code for this class]              │
└──────────┴───────────────────────────────────────────────────┘
```

**Admin Dashboard:**

```
┌──────────────────────────────────────────────────────────────┐
│  SmartEdVision (Admin)                   Welcome, Admin 👋    │
├──────────┬───────────────────────────────────────────────────┤
│          │                                                    │
│ SIDEBAR  │  📊 SYSTEM OVERVIEW                               │
│          │  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐  │
│ 🏠 Home  │  │ 500    │  │ 25     │  │ 87%    │  │ 120    │  │
│ 👥 Users │  │Students│  │Teachers│  │Avg Att │  │Tasks   │  │
│ ⚙️ Config│  └────────┘  └────────┘  └────────┘  └────────┘  │
│ 📊 Stats │                                                    │
│ 🗺️ GeoFen│  📈 WEEKLY ATTENDANCE TREND                      │
│          │  ┌─────────────────────────────────────────────┐   │
│          │  │  90%|     ___                               │   │
│          │  │  85%|    /   \    ___                        │   │
│          │  │  80%|___/     \__/   \___                    │   │
│          │  │     Mon  Tue  Wed  Thu  Fri                 │   │
│          │  └─────────────────────────────────────────────┘   │
│          │                                                    │
│          │  👥 MANAGE USERS                                   │
│          │  [Add Student] [Add Teacher] [Import CSV]          │
│          │                                                    │
│          │  🗺️ GEO-FENCE CONFIG                              │
│          │  Campus Center: 12.9716, 77.5946                  │
│          │  Radius: 500m  [Edit]                             │
└──────────┴───────────────────────────────────────────────────┘
```

---

## 6. Database Schema (Supabase PostgreSQL)

Run these SQL commands in the **Supabase SQL Editor** to create all tables.

```sql
-- ============================================
-- SmartEdVision Database Schema
-- Run this in Supabase SQL Editor
-- ============================================

-- 1. Profiles table (extends Supabase auth.users)
CREATE TABLE profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'teacher', 'admin')),
    department TEXT,
    semester INTEGER,
    section TEXT,
    email TEXT,
    interests TEXT[],
    career_goal TEXT,
    learning_style TEXT DEFAULT 'visual',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Face encodings
CREATE TABLE faces (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES profiles(id) ON DELETE CASCADE,
    encoding JSONB NOT NULL,       -- 128-d vector stored as JSON array
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Subjects
CREATE TABLE subjects (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT UNIQUE NOT NULL,
    department TEXT,
    semester INTEGER,
    teacher_id UUID REFERENCES profiles(id)
);

-- 4. Timetable
CREATE TABLE timetable (
    id BIGSERIAL PRIMARY KEY,
    subject_id BIGINT REFERENCES subjects(id),
    section TEXT NOT NULL,
    day TEXT NOT NULL,              -- Monday, Tuesday, etc.
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    room_number TEXT
);

-- 5. Attendance
CREATE TABLE attendance (
    id BIGSERIAL PRIMARY KEY,
    student_id UUID REFERENCES profiles(id),
    subject_id BIGINT REFERENCES subjects(id),
    timetable_id BIGINT REFERENCES timetable(id),
    date DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Present', 'Absent', 'Late')),
    method TEXT NOT NULL CHECK (method IN ('face', 'qr', 'manual')),
    confidence_score REAL,
    latitude REAL,
    longitude REAL,
    marked_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(student_id, subject_id, date, timetable_id)
);

-- 6. QR Sessions
CREATE TABLE qr_sessions (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT UNIQUE NOT NULL,
    teacher_id UUID REFERENCES profiles(id),
    subject_id BIGINT REFERENCES subjects(id),
    timetable_id BIGINT REFERENCES timetable(id),
    token TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    is_active BOOLEAN DEFAULT TRUE
);

-- 7. Geo-fence Configuration
CREATE TABLE geo_fence (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    center_latitude REAL NOT NULL,
    center_longitude REAL NOT NULL,
    radius_meters REAL NOT NULL DEFAULT 500,
    is_active BOOLEAN DEFAULT TRUE
);

-- 8. AI Recommendations
CREATE TABLE recommendations (
    id BIGSERIAL PRIMARY KEY,
    student_id UUID REFERENCES profiles(id),
    title TEXT NOT NULL,
    description TEXT,
    type TEXT CHECK (type IN (
        'revision', 'quiz', 'coding', 
        'reading', 'skill_building'
    )),
    subject TEXT,
    estimated_minutes INTEGER,
    priority TEXT CHECK (priority IN ('high', 'medium', 'low')),
    reason TEXT,
    status TEXT DEFAULT 'pending' CHECK (status IN (
        'pending', 'in_progress', 'completed', 'skipped'
    )),
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- 9. Student Scores (for AI context)
CREATE TABLE student_scores (
    id BIGSERIAL PRIMARY KEY,
    student_id UUID REFERENCES profiles(id),
    subject_id BIGINT REFERENCES subjects(id),
    assessment_type TEXT,          -- quiz, midterm, assignment
    score REAL NOT NULL,
    max_score REAL NOT NULL,
    date DATE,
    UNIQUE(student_id, subject_id, assessment_type, date)
);

-- 10. Notifications
CREATE TABLE notifications (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES profiles(id),
    title TEXT NOT NULL,
    message TEXT,
    type TEXT,                     -- attendance_warning, recommendation, system
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================
-- Trigger: Auto-create profile after signup
-- ============================================
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, full_name, role, email)
    VALUES (
        NEW.id,
        NEW.raw_user_meta_data->>'full_name',
        NEW.raw_user_meta_data->>'role',
        NEW.email
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ============================================
-- Row Level Security (RLS) Policies
-- ============================================
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE attendance ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendations ENABLE ROW LEVEL SECURITY;

-- Students can read their own profile
CREATE POLICY "Users can view own profile" ON profiles
    FOR SELECT USING (auth.uid() = id);

-- Students can view their own attendance
CREATE POLICY "Students view own attendance" ON attendance
    FOR SELECT USING (auth.uid() = student_id);

-- Teachers can view attendance for their subjects
CREATE POLICY "Teachers view class attendance" ON attendance
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM subjects 
            WHERE subjects.id = attendance.subject_id 
            AND subjects.teacher_id = auth.uid()
        )
    );

-- Students can view their own recommendations
CREATE POLICY "Students view own recommendations" ON recommendations
    FOR SELECT USING (auth.uid() = student_id);

-- ============================================
-- Insert sample geo-fence (update with your college coordinates)
-- ============================================
INSERT INTO geo_fence (name, center_latitude, center_longitude, radius_meters)
VALUES ('Main Campus', 12.9716, 77.5946, 500);
```

---

## 7. Complete API Design (FastAPI)

### 7.1 All Endpoints

```
BASE URL: http://localhost:8000/api

─────────────────────────────────────────────────────────
AUTHENTICATION (handled by Supabase on frontend)
─────────────────────────────────────────────────────────
  Frontend calls Supabase Auth directly.
  Backend receives access_token in Authorization header.
  Backend verifies token using supabase.auth.get_user(token).

─────────────────────────────────────────────────────────
FACE ENROLLMENT & RECOGNITION
─────────────────────────────────────────────────────────
  POST  /api/face/enroll
        Body: { images: [base64_1, base64_2, base64_3] }
        Auth: Student
        → Generates encoding, saves to DB

  POST  /api/face/recognize
        Body: { image: base64 }
        Auth: Student
        → Returns { match, user_id, confidence }

─────────────────────────────────────────────────────────
ATTENDANCE
─────────────────────────────────────────────────────────
  POST  /api/attendance/mark-face
        Body: { image: base64, latitude, longitude, 
                subject_id, timetable_id }
        Auth: Student
        → Face recognition + geo-fence + save record

  POST  /api/attendance/mark-qr
        Body: { qr_data: {session_id, token}, 
                latitude, longitude }
        Auth: Student
        → QR validation + geo-fence + save record

  POST  /api/attendance/mark-manual
        Body: { student_id, subject_id, timetable_id, 
                status }
        Auth: Teacher
        → Teacher manually marks a student

  GET   /api/attendance/my-history
        Query: ?from_date=2025-01-01&to_date=2025-06-30
        Auth: Student
        → Returns student's own attendance records

  GET   /api/attendance/class/{subject_id}
        Query: ?date=2025-01-15
        Auth: Teacher
        → Returns all students' attendance for a class

  GET   /api/attendance/stats/me
        Auth: Student
        → Returns { total_classes, present, absent, 
                    percentage, subject_wise_breakdown }

  GET   /api/attendance/stats/class/{subject_id}
        Auth: Teacher
        → Returns class-level stats

─────────────────────────────────────────────────────────
QR CODE
─────────────────────────────────────────────────────────
  POST  /api/qr/generate
        Body: { subject_id, timetable_id }
        Auth: Teacher
        → Returns { qr_image_base64, session_id, 
                    expires_in }

─────────────────────────────────────────────────────────
GEO-FENCE
─────────────────────────────────────────────────────────
  POST  /api/geofence/validate
        Body: { latitude, longitude }
        Auth: Student
        → Returns { valid, distance, campus_name }

  GET   /api/geofence/config
        Auth: Admin
        → Returns all geo-fence configs

  PUT   /api/geofence/config/{id}
        Body: { center_latitude, center_longitude,
                radius_meters }
        Auth: Admin
        → Updates geo-fence settings

─────────────────────────────────────────────────────────
AI RECOMMENDATIONS
─────────────────────────────────────────────────────────
  GET   /api/recommendations/generate
        Auth: Student
        → Calls Gemini API, returns 5 personalized tasks

  GET   /api/recommendations/my-tasks
        Query: ?status=pending
        Auth: Student
        → Returns student's recommendation history

  PUT   /api/recommendations/{id}/status
        Body: { status: "completed" | "skipped" }
        Auth: Student
        → Updates task status

  POST  /api/ai/chat
        Body: { question: "How do I prepare for DBMS?" }
        Auth: Student
        → Direct Gemini query, returns answer

─────────────────────────────────────────────────────────
TIMETABLE
─────────────────────────────────────────────────────────
  GET   /api/timetable/my-schedule
        Query: ?day=Monday
        Auth: Student
        → Returns student's timetable for the day

  GET   /api/timetable/free-periods
        Query: ?date=2025-01-15
        Auth: Student
        → Returns list of free period slots

  POST  /api/timetable
        Body: { subject_id, section, day, start_time, 
                end_time, room_number }
        Auth: Admin
        → Creates a timetable entry

  GET   /api/timetable/teacher/my-classes
        Auth: Teacher
        → Returns teacher's class schedule

─────────────────────────────────────────────────────────
REPORTS
─────────────────────────────────────────────────────────
  GET   /api/reports/attendance/pdf
        Query: ?subject_id=1&from=2025-01-01&to=2025-01-31
        Auth: Teacher
        → Downloads attendance report as PDF

  GET   /api/reports/attendance/excel
        Query: ?subject_id=1&from=2025-01-01&to=2025-01-31
        Auth: Teacher
        → Downloads attendance report as Excel

─────────────────────────────────────────────────────────
ADMIN
─────────────────────────────────────────────────────────
  GET   /api/admin/dashboard-stats
        Auth: Admin
        → Returns { total_students, total_teachers, 
                    avg_attendance, active_recommendations }

  GET   /api/admin/users
        Query: ?role=student&department=CSE
        Auth: Admin
        → Returns list of users with filters

  DELETE /api/admin/users/{id}
        Auth: Admin
        → Removes a user

  GET   /api/admin/attendance-trends
        Query: ?period=weekly
        Auth: Admin
        → Returns aggregated attendance data for charts
```

---

## 8. Project Folder Structure

```
SmartEdVision/
│
├── backend/
│   ├── main.py                         # FastAPI entry point
│   ├── config.py                       # Environment variables & Supabase config
│   ├── dependencies.py                 # Auth dependency (verify Supabase token)
│   │
│   ├── routers/                        # API route handlers
│   │   ├── __init__.py
│   │   ├── attendance.py               # /api/attendance/* endpoints
│   │   ├── face.py                     # /api/face/* endpoints
│   │   ├── qr.py                       # /api/qr/* endpoints
│   │   ├── geofence.py                 # /api/geofence/* endpoints
│   │   ├── recommendations.py          # /api/recommendations/* endpoints
│   │   ├── timetable.py                # /api/timetable/* endpoints
│   │   ├── reports.py                  # /api/reports/* endpoints
│   │   └── admin.py                    # /api/admin/* endpoints
│   │
│   ├── services/                       # Business logic (core code)
│   │   ├── __init__.py
│   │   ├── face_recognition_service.py # Face detection & matching
│   │   ├── geofence_service.py         # Location validation
│   │   ├── qr_service.py              # QR generation & validation
│   │   ├── attendance_service.py       # Attendance CRUD operations
│   │   ├── ai_agent.py                # Google Gemini integration
│   │   ├── timetable_service.py       # Timetable & free period logic
│   │   └── report_service.py          # PDF & Excel generation
│   │
│   ├── requirements.txt               # Python dependencies
│   └── .env                           # Environment variables
│
├── frontend/
│   ├── public/
│   │   └── index.html
│   │
│   ├── src/
│   │   ├── main.jsx                    # React entry point
│   │   ├── App.jsx                     # Root component with routing
│   │   │
│   │   ├── lib/
│   │   │   ├── supabase.js            # Supabase client init
│   │   │   └── api.js                 # Axios instance for FastAPI
│   │   │
│   │   ├── context/
│   │   │   └── AuthContext.jsx        # Auth state management
│   │   │
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── Navbar.jsx
│   │   │   │   ├── Sidebar.jsx
│   │   │   │   └── ProtectedRoute.jsx
│   │   │   │
│   │   │   ├── attendance/
│   │   │   │   ├── FaceCapture.jsx     # Webcam component
│   │   │   │   ├── QRScanner.jsx       # QR scanner component
│   │   │   │   ├── AttendanceTable.jsx # Attendance history table
│   │   │   │   └── AttendanceStats.jsx # Charts & percentages
│   │   │   │
│   │   │   ├── recommendations/
│   │   │   │   ├── TaskCard.jsx        # Single recommendation card
│   │   │   │   ├── TaskList.jsx        # List of recommendations
│   │   │   │   └── AIChatBox.jsx       # Chat with Gemini agent
│   │   │   │
│   │   │   └── dashboard/
│   │   │       ├── StudentDashboard.jsx
│   │   │       ├── TeacherDashboard.jsx
│   │   │       └── AdminDashboard.jsx
│   │   │
│   │   ├── pages/
│   │   │   ├── LoginPage.jsx
│   │   │   ├── RegisterPage.jsx
│   │   │   ├── DashboardPage.jsx       # Renders role-based dashboard
│   │   │   ├── AttendancePage.jsx      # Mark attendance (face/QR)
│   │   │   ├── HistoryPage.jsx         # View attendance history
│   │   │   ├── RecommendationsPage.jsx # AI tasks & chat
│   │   │   ├── TimetablePage.jsx       # View schedule
│   │   │   ├── ReportsPage.jsx         # Download reports (teacher)
│   │   │   ├── AdminUsersPage.jsx      # Manage users (admin)
│   │   │   └── SettingsPage.jsx        # Profile, geo-fence config
│   │   │
│   │   └── styles/
│   │       └── index.css               # Tailwind imports
│   │
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── postcss.config.js
│
├── dataset/                            # Face enrollment images (local)
│   ├── student1/
│   │   ├── img1.jpg
│   │   ├── img2.jpg
│   │   └── img3.jpg
│   └── student2/
│       ├── img1.jpg
│       └── img2.jpg
│
└── README.md
```

---

## 9. Required Dependencies

### 9.1 Backend (`backend/requirements.txt`)

```text
# Web Framework
fastapi==0.115.0
uvicorn==0.30.0
python-multipart==0.0.9

# Supabase
supabase==2.10.0

# Face Recognition
face-recognition==1.3.0
dlib==19.24.6
opencv-python==4.10.0.84
Pillow==10.4.0
numpy==1.26.4

# Geo-fencing
geopy==2.4.1

# QR Code
qrcode==7.4.2
pyotp==2.9.0

# AI Agent
google-generativeai==0.8.0

# Data & Reports
pandas==2.2.2
matplotlib==3.9.0
plotly==5.24.0
fpdf2==2.8.1
openpyxl==3.1.5

# Utilities
python-dotenv==1.0.1
httpx==0.27.0
```

### 9.2 Frontend (`frontend/package.json`)

```json
{
  "name": "smartedvision-frontend",
  "version": "1.0.0",
  "scripts": {
    "dev": "vite",
    "build": "vite build"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.26.0",
    "@supabase/supabase-js": "^2.45.0",
    "axios": "^1.7.7",
    "recharts": "^2.12.7",
    "react-webcam": "^7.2.0",
    "html5-qrcode": "^2.3.8",
    "react-hot-toast": "^2.4.1",
    "lucide-react": "^0.441.0",
    "date-fns": "^3.6.0",
    "clsx": "^2.1.1"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.1",
    "vite": "^5.4.0",
    "tailwindcss": "^3.4.10",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.41"
  }
}
```

---

## 10. Environment Variables

### Backend `.env`

```env
# Supabase
SUPABASE_URL=http://localhost:54321
SUPABASE_KEY=your-supabase-anon-key
SUPABASE_SERVICE_KEY=your-supabase-service-role-key

# Google Gemini
GEMINI_API_KEY=your-google-gemini-api-key

# Geo-fence Defaults
DEFAULT_CAMPUS_LAT=12.9716
DEFAULT_CAMPUS_LNG=77.5946
DEFAULT_CAMPUS_RADIUS=500

# QR
QR_SECRET=your-random-secret-for-qr

# App
APP_NAME=SmartEdVision
DEBUG=True
```

### Frontend `.env`

```env
VITE_SUPABASE_URL=http://localhost:54321
VITE_SUPABASE_ANON_KEY=your-supabase-anon-key
VITE_API_BASE_URL=http://localhost:8000/api
```

---

## 11. Key Backend Files (Skeleton Code)

### `backend/main.py`

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import (
    attendance, face, qr, geofence, 
    recommendations, timetable, reports, admin
)

app = FastAPI(title="SmartEdVision API", version="1.0.0")

# Allow React frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite default port
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(face.router,            prefix="/api/face",            tags=["Face"])
app.include_router(attendance.router,      prefix="/api/attendance",      tags=["Attendance"])
app.include_router(qr.router,             prefix="/api/qr",             tags=["QR Code"])
app.include_router(geofence.router,       prefix="/api/geofence",       tags=["Geo-Fence"])
app.include_router(recommendations.router, prefix="/api/recommendations", tags=["AI"])
app.include_router(timetable.router,      prefix="/api/timetable",      tags=["Timetable"])
app.include_router(reports.router,        prefix="/api/reports",         tags=["Reports"])
app.include_router(admin.router,          prefix="/api/admin",          tags=["Admin"])

@app.get("/")
def root():
    return {"message": "SmartEdVision API is running"}
```

### `backend/config.py`

```python
import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

def get_supabase_client() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def get_supabase_admin() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
```

### `backend/dependencies.py`

```python
from fastapi import Depends, HTTPException, Header
from config import get_supabase_client

async def get_current_user(authorization: str = Header(...)):
    """
    Extract and verify Supabase access token from 
    Authorization header.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    
    token = authorization.replace("Bearer ", "")
    supabase = get_supabase_client()
    
    try:
        user_response = supabase.auth.get_user(token)
        user = user_response.user
        
        if not user:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        # Fetch profile with role
        profile = supabase.table("profiles").select("*").eq(
            "id", user.id
        ).single().execute()
        
        return {
            "id": user.id,
            "email": user.email,
            "role": profile.data["role"],
            "full_name": profile.data["full_name"],
            "department": profile.data.get("department"),
            "semester": profile.data.get("semester"),
            "section": profile.data.get("section")
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Auth failed: {str(e)}")


def require_role(required_role: str):
    """Dependency to check user role"""
    async def role_checker(user=Depends(get_current_user)):
        if user["role"] != required_role and user["role"] != "admin":
            raise HTTPException(
                status_code=403, 
                detail=f"Access denied. Required role: {required_role}"
            )
        return user
    return role_checker
```

### `backend/routers/attendance.py` (Example Router)

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, date

from dependencies import get_current_user, require_role
from config import get_supabase_client
from services.face_recognition_service import FaceRecognitionService
from services.geofence_service import GeofenceService

router = APIRouter()


class FaceAttendanceRequest(BaseModel):
    image: str                  # base64 encoded image
    latitude: float
    longitude: float
    subject_id: int
    timetable_id: int


class QRAttendanceRequest(BaseModel):
    qr_data: dict
    latitude: float
    longitude: float


@router.post("/mark-face")
async def mark_attendance_face(
    request: FaceAttendanceRequest,
    user=Depends(require_role("student"))
):
    supabase = get_supabase_client()
    
    # Step 1: Recognize face
    face_service = FaceRecognitionService(supabase)
    recognition = face_service.recognize_face(request.image)
    
    if not recognition.get("match"):
        raise HTTPException(
            status_code=400, 
            detail=recognition.get("message", "Face not recognized")
        )
    
    # Verify recognized user matches logged-in user
    if recognition["user_id"] != user["id"]:
        raise HTTPException(
            status_code=403, 
            detail="Face does not match your account"
        )
    
    # Step 2: Validate geo-fence
    geo_service = GeofenceService(supabase)
    location = geo_service.validate_location(
        request.latitude, request.longitude
    )
    
    if not location["valid"]:
        raise HTTPException(
            status_code=400, 
            detail=location.get("message", "Outside campus")
        )
    
    # Step 3: Check if already marked
    today = date.today().isoformat()
    existing = supabase.table("attendance").select("id").eq(
        "student_id", user["id"]
    ).eq("subject_id", request.subject_id).eq(
        "date", today
    ).eq("timetable_id", request.timetable_id).execute()
    
    if existing.data:
        raise HTTPException(
            status_code=400, 
            detail="Attendance already marked for this class today"
        )
    
    # Step 4: Save attendance
    supabase.table("attendance").insert({
        "student_id": user["id"],
        "subject_id": request.subject_id,
        "timetable_id": request.timetable_id,
        "date": today,
        "status": "Present",
        "method": "face",
        "confidence_score": recognition["confidence"],
        "latitude": request.latitude,
        "longitude": request.longitude
    }).execute()
    
    return {
        "success": True,
        "message": "Attendance marked successfully via face recognition",
        "confidence": recognition["confidence"],
        "campus": location.get("campus_name")
    }


@router.get("/my-history")
async def get_my_attendance(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    user=Depends(require_role("student"))
):
    supabase = get_supabase_client()
    
    query = supabase.table("attendance").select(
        "*, subjects(name, code)"
    ).eq("student_id", user["id"]).order("date", desc=True)
    
    if from_date:
        query = query.gte("date", from_date)
    if to_date:
        query = query.lte("date", to_date)
    
    result = query.execute()
    return {"attendance": result.data}


@router.get("/stats/me")
async def get_my_stats(user=Depends(require_role("student"))):
    supabase = get_supabase_client()
    
    all_records = supabase.table("attendance").select("*").eq(
        "student_id", user["id"]
    ).execute()
    
    records = all_records.data or []
    total = len(records)
    present = len([r for r in records if r["status"] == "Present"])
    
    return {
        "total_classes": total,
        "present": present,
        "absent": total - present,
        "percentage": round(present / total * 100, 1) if total > 0 else 0
    }


@router.get("/class/{subject_id}")
async def get_class_attendance(
    subject_id: int,
    attendance_date: Optional[str] = None,
    user=Depends(require_role("teacher"))
):
    supabase = get_supabase_client()
    
    target_date = attendance_date or date.today().isoformat()
    
    result = supabase.table("attendance").select(
        "*, profiles(full_name, email)"
    ).eq("subject_id", subject_id).eq("date", target_date).execute()
    
    return {"date": target_date, "records": result.data}
```

---

## 12. Key Frontend Files (Skeleton Code)

### `frontend/src/lib/supabase.js`

```javascript
import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseKey = import.meta.env.VITE_SUPABASE_ANON_KEY

export const supabase = createClient(supabaseUrl, supabaseKey)
```

### `frontend/src/lib/api.js`

```javascript
import axios from 'axios'
import { supabase } from './supabase'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL
})

// Automatically attach Supabase access token to every request
api.interceptors.request.use(async (config) => {
  const { data: { session } } = await supabase.auth.getSession()
  
  if (session?.access_token) {
    config.headers.Authorization = `Bearer ${session.access_token}`
  }
  
  return config
})

export default api
```

### `frontend/src/context/AuthContext.jsx`

```jsx
import { createContext, useContext, useState, useEffect } from 'react'
import { supabase } from '../lib/supabase'
import api from '../lib/api'

const AuthContext = createContext()

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Check existing session
    supabase.auth.getSession().then(({ data: { session } }) => {
      if (session?.user) {
        setUser(session.user)
        fetchProfile(session.user.id)
      }
      setLoading(false)
    })

    // Listen for auth changes
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (event, session) => {
        if (session?.user) {
          setUser(session.user)
          fetchProfile(session.user.id)
        } else {
          setUser(null)
          setProfile(null)
        }
      }
    )

    return () => subscription.unsubscribe()
  }, [])

  async function fetchProfile(userId) {
    const { data } = await supabase
      .from('profiles')
      .select('*')
      .eq('id', userId)
      .single()
    setProfile(data)
  }

  async function signUp(email, password, metadata) {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { data: metadata }
    })
    if (error) throw error
    return data
  }

  async function signIn(email, password) {
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password
    })
    if (error) throw error
    return data
  }

  async function signOut() {
    await supabase.auth.signOut()
    setUser(null)
    setProfile(null)
  }

  return (
    <AuthContext.Provider value={{
      user, profile, loading,
      signUp, signIn, signOut
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
```

---

## 13. Development Roadmap

### Phase 1 — Foundation (Week 1-2)

| Day | Task |
|---|---|
| 1-2 | Set up Supabase project (cloud free tier). Create all DB tables via SQL editor. |
| 3-4 | Set up FastAPI project. Create `config.py`, `dependencies.py`, `main.py`. Test with `/` endpoint. |
| 5-6 | Set up React project with Vite + TailwindCSS. Create Supabase client. |
| 7-8 | Build Login and Register pages. Connect to Supabase Auth. |
| 9-10 | Build AuthContext. Create ProtectedRoute. Build basic Sidebar and Navbar. |
| 11-12 | Create role-based routing (student/teacher/admin see different dashboards). |
| 13-14 | Buffer / testing / fixing bugs. |

### Phase 2 — Face Recognition + Attendance (Week 3-4)

| Day | Task |
|---|---|
| 1-2 | Build Face Enrollment page. Webcam captures 3 photos. Send to FastAPI. |
| 3-4 | Write `face_recognition_service.py`. Encode faces. Store in Supabase. |
| 5-6 | Build Attendance page. Webcam captures single photo → calls `/mark-face`. |
| 7-8 | Write `geofence_service.py`. Integrate browser GPS. Validate location. |
| 9-10 | Build QR generation (teacher side) and QR scanner (student side). |
| 11-12 | Build Attendance History page with table and filters. |
| 13-14 | Build attendance stats (overall %, subject-wise breakdown, charts). |

### Phase 3 — AI Agent + Recommendations (Week 5-6)

| Day | Task |
|---|---|
| 1-2 | Get Google Gemini API key (free). Test basic prompt in Python. |
| 3-4 | Write `ai_agent.py`. Build prompt with student context. Parse JSON response. |
| 5-6 | Write timetable service. Detect free periods. |
| 7-8 | Build Recommendations page. Show AI tasks as cards. Add "Complete" and "Skip" buttons. |
| 9-10 | Build AI Chat feature. Student asks question → Gemini responds. |
| 11-12 | Save recommendations to DB. Show history of completed tasks. |
| 13-14 | Test with different student profiles. Refine prompts. |

### Phase 4 — Dashboards + Reports (Week 7-8)

| Day | Task |
|---|---|
| 1-2 | Build Student Dashboard (attendance %, AI tasks, schedule). |
| 3-4 | Build Teacher Dashboard (class list, QR generator, reports). |
| 5-6 | Build Admin Dashboard (system stats, user management, geo-fence config). |
| 7-8 | Write `report_service.py`. Generate PDF and Excel reports. |
| 9-10 | Add charts using Recharts (attendance trends, weekly graph). |
| 11-12 | Add Notifications (low attendance warnings, new AI tasks). |
| 13-14 | End-to-end testing. Fix UI/UX issues. |

### Phase 5 — Polish + Documentation (Week 9-10)

| Day | Task |
|---|---|
| 1-3 | Test all features thoroughly. Fix edge cases. |
| 4-5 | Prepare demo data (5-10 fake students, sample timetable, scores). |
| 6-7 | Write README with setup instructions. |
| 8-10 | Prepare project report, PPT, and viva answers. |

---

## 14. How to Run the Project (Setup Guide)

### Step 1: Set Up Supabase
```
1. Go to supabase.com → Create free account → New Project
2. Copy SUPABASE_URL and SUPABASE_ANON_KEY from Settings > API
3. Go to SQL Editor → Paste the full schema SQL from Section 6
4. Click "Run" to create all tables
```

### Step 2: Get Google Gemini API Key
```
1. Go to aistudio.google.com
2. Click "Get API Key" → Create key
3. Copy the key (free tier: 15 req/min)
```

### Step 3: Set Up Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

pip install -r requirements.txt

# Create .env file with your keys (see Section 10)

uvicorn main:app --reload --port 8000
```

### Step 4: Set Up Frontend
```bash
cd frontend
npm install

# Create .env file with Supabase keys (see Section 10)

npm run dev
```

### Step 5: Open in Browser
```
Frontend: http://localhost:5173
Backend API Docs: http://localhost:8000/docs
```

---

## 15. Risk Analysis

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| `face_recognition` fails to install (dlib dependency) | Medium | High | Use pre-built wheels: `pip install dlib` on Python 3.10. Use conda if pip fails. |
| Poor webcam quality | Medium | Medium | Allow multiple capture attempts. Add image brightness check before processing. |
| Gemini API rate limit hit | Low | Low | Free tier is 15 req/min. Cache recommendations. Add rule-based fallback. |
| Supabase free tier limits | Low | Low | Free tier gives 500MB DB + 50K auth users. More than enough for FYP. |
| GPS not available on desktop browser | Medium | Medium | Allow manual location input for demo. Mock coordinates for testing. |
| Face recognition accuracy drops with many students | Low | Medium | Keep enrollment photos high quality. Use multiple photos per student. |

---

## 16. Viva Preparation (Expected Questions & Answers)

| Question | Key Answer |
|---|---|
| Why face recognition over fingerprint? | Non-intrusive, no hardware needed, works with standard webcam, more hygienic |
| How do you prevent photo spoofing? | Liveness detection (blink detection via OpenCV). For FYP scope, we acknowledge this as a future enhancement. |
| Why Supabase? | Free PostgreSQL + built-in auth + real-time capabilities. No need to manage database server manually. |
| How does geo-fencing work? | Browser provides GPS coordinates. Backend calculates distance from campus center using Haversine formula (geopy). If within radius, attendance allowed. |
| What if Gemini API is down? | Fallback to rule-based recommendations based on student scores (weak subject revision). |
| How is this different from existing systems? | Combines identity verification (face) + location verification (geo-fence) + AI productivity (Gemini) in one platform. No existing system does all three. |
| What is the accuracy of face recognition? | face_recognition library achieves 99.38% on LFW benchmark. In real conditions with good lighting, 95%+ expected. |
| How does the AI agent work? | Collects student context (scores, interests, timetable) → builds a structured prompt → sends to Google Gemini → parses JSON response → displays recommendations. |