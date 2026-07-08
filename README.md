# SmartEdVision — AI-Powered Attendance & Productivity System

A full-stack web application for colleges and universities that solves three core problems:

- **Attendance fraud** — via face recognition + geo-fencing
- **Wasted free periods** — via a Google Gemini AI agent that generates personalized learning tasks
- **Fragmented academic management** — by unifying attendance, timetable, AI recommendations, and reporting in one platform

Built with Python + Streamlit, backed by Supabase (PostgreSQL + Auth), and powered by the Google Gemini API.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Database Setup](#database-setup)
- [Running the App](#running-the-app)
- [Running Tests](#running-tests)
- [User Roles & Dashboard](#user-roles--dashboard)
- [Excel Upload Workflows](#excel-upload-workflows)
- [Key Services](#key-services)
- [Tech Stack](#tech-stack)

---

## Features

| Feature | Description |
|---|---|
| Unified Dashboard | All features inside one role-aware dashboard — no separate pages |
| Face Recognition Attendance | Students mark attendance via webcam; OpenCV Haar Cascade + multi-feature embeddings |
| QR Code Attendance | Time-limited TOTP QR codes generated per class slot |
| Geo-Fencing | Attendance only accepted within campus boundaries |
| Class Enrollments | Students are linked to subjects/sections via `class_enrollments` table |
| Excel Bulk Upload | Teachers and admins can upload students, timetables, and subjects via Excel |
| AI Recommendations | Google Gemini generates 5 personalized learning tasks during free periods |
| AI Chat | Students ask academic/career questions and get context-aware answers |
| Timetable Management | Add entries manually or via Excel; overlap detection built in |
| Attendance Reports | PDF and Excel reports downloadable by teachers and admins |
| Notifications | In-app alerts for enrollment, timetable updates, low attendance, AI tasks |
| Role-Based Access | Student / Teacher / Admin views with strict sidebar navigation |

---

## Architecture

```
Browser
  └── Streamlit App (app.py + pages/1_Dashboard.py)
        └── Python Service Layer (services/)
              ├── auth_service.py             — Supabase Auth
              ├── face_recognition_service.py — OpenCV Haar Cascade + multi-feature embeddings
              ├── geofence_service.py         — geopy Haversine
              ├── qr_service.py               — qrcode + pyotp TOTP
              ├── attendance_service.py       — attendance CRUD + notifications
              ├── timetable_service.py        — free period detection
              ├── ai_agent.py                 — Google Gemini + fallback engine
              └── report_service.py           — fpdf2 + openpyxl
                    └── Supabase (PostgreSQL + RLS + Auth)
                          └── External APIs: Gemini, Browser GPS
```

---

## Project Structure

```
.
├── app.py                          # Entry point — login / register page only
├── pages/
│   └── 1_Dashboard.py              # Unified role-aware dashboard (all features here)
├── services/
│   ├── auth_service.py
│   ├── face_recognition_service.py
│   ├── geofence_service.py
│   ├── qr_service.py
│   ├── attendance_service.py
│   ├── timetable_service.py
│   ├── ai_agent.py
│   └── report_service.py
├── utils/
│   ├── supabase_client.py          # Singleton Supabase client (anon + service)
│   └── helpers.py                  # require_auth() / require_role() guards
├── supabase/
│   └── migrations/
│       ├── 001_initial_schema.sql  # All 10 core tables + roll_number
│       ├── 002_rls_policies.sql    # Row Level Security policies
│       ├── 003_add_roll_number.sql # roll_number column + indexes
│       └── 004_class_enrollments.sql # class_enrollments table
├── data/
│   └── haarcascade_frontalface_default.xml
├── tests/
│   ├── unit/
│   └── integration/
├── check_setup.py                  # Diagnostic script — run before first launch
├── requirements.txt
└── .env
```

---

## Prerequisites

- **Python 3.10+**
- A **Supabase** project (free tier works) — [supabase.com](https://supabase.com)
- A **Google Gemini API key** (free tier: 15 RPM, 1M tokens/day) — [aistudio.google.com](https://aistudio.google.com)
- **libzbar** — required by `pyzbar` for QR decoding
  - Windows: included automatically via the `pyzbar` wheel
  - macOS: `brew install zbar`
  - Linux: `sudo apt-get install libzbar0`

> No CMake or C++ compiler needed — face recognition uses pure OpenCV + scikit-learn.

---

## Installation

```bash
git clone <Uchiha-byte/SmartEdVision>
cd SmartEdVision

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

Run the diagnostic script to verify everything is connected before starting:

```bash
python check_setup.py
```

---

## Configuration

Create a `.env` file in the project root:

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-role-key
GEMINI_API_KEY=your-gemini-api-key
```

| Variable | Where to find it |
|---|---|
| `SUPABASE_URL` | Supabase Dashboard → Project Settings → API → Project URL |
| `SUPABASE_ANON_KEY` | Supabase Dashboard → Project Settings → API → `anon public` key |
| `SUPABASE_SERVICE_KEY` | Supabase Dashboard → Project Settings → API → `service_role` key |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) |

> Never commit `.env` to version control.

---

## Database Setup

Run all migration files in order in your Supabase project's **SQL Editor**:

| File | Purpose |
|---|---|
| `001_initial_schema.sql` | Creates all 10 core tables |
| `002_rls_policies.sql` | Enables Row Level Security |
| `003_add_roll_number.sql` | Adds `roll_number` to profiles |
| `004_class_enrollments.sql` | Adds `class_enrollments` table |

### Tables

| Table | Purpose |
|---|---|
| `profiles` | User profiles (students, teachers, admins) with roll_number |
| `faces` | Face embeddings per student (JSONB) |
| `subjects` | Course definitions with teacher assignment |
| `timetable` | Class schedule entries with overlap prevention |
| `class_enrollments` | Student ↔ subject+section mapping (source of truth) |
| `attendance` | Attendance records (face / QR / manual) |
| `qr_sessions` | Time-limited QR code sessions |
| `geo_fence` | Campus boundary definitions |
| `recommendations` | AI-generated learning tasks |
| `student_scores` | Assessment scores per subject |
| `notifications` | In-app notification records |

---

## Running the App

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`.

### First-time setup order

1. Register an **admin** account via the Register tab
2. Admin → Users → Bulk Upload (Excel) — import teachers and students
3. Admin → Timetable → Manage Subjects — add subjects and assign teachers
4. Admin → Timetable → Upload Timetable (Excel) — bulk-add schedule entries
5. Admin → Geo-Fence — set campus boundary
6. Teacher → Upload Students — enroll students into their subject/section
7. Students log in and enroll their face via Mark Attendance → Face Recognition

---

## Running Tests

```bash
# Unit + property tests
pytest tests/unit/ -v --hypothesis-seed=0

# Integration tests (requires live Supabase)
pytest tests/integration/ -v
```

---

## User Roles & Dashboard

All features live inside `pages/1_Dashboard.py`. Navigation is via the sidebar radio menu, gated by role.

### Student sidebar
| Section | What it does |
|---|---|
| Home | Attendance overview, today's enrolled classes, pending AI tasks |
| Mark Attendance | Face recognition or QR — only for enrolled classes today |
| AI Tasks | Generate recommendations + AI chat |
| Timetable | View weekly schedule from enrollments |
| Notifications | Unread alerts (enrollment, timetable updates, low attendance) |

### Teacher sidebar
| Section | What it does |
|---|---|
| Home | Assigned subjects + today's classes |
| QR Attendance | Generate class-specific QR code |
| Manual Attendance | Mark attendance — shows only enrolled students for that slot |
| Attendance Records | View/filter records by subject and date |
| Timetable | View schedule, add entries manually, or upload via Excel |
| Reports | Download PDF/Excel attendance reports |
| Upload Students | Bulk import students + auto-enroll into subject/section |
| Face Enrollment | Enroll or re-enroll a student's face |

### Admin sidebar
| Section | What it does |
|---|---|
| Home | System-wide stats + weekly attendance chart |
| Users | View all users, bulk upload via Excel, add/delete single users |
| Timetable | Full CRUD — view, add entries, upload Excel, manage subjects |
| Reports | Download reports for any subject |
| Geo-Fence | Configure campus boundary |
| Face Enrollment | View enrollment status, clear face data |
| Analytics | Attendance breakdown by subject |

---

## Excel Upload Workflows

All data entry supports Excel upload. Download the template from each upload section.

### Admin — Bulk User Upload
Columns: `full_name`, `email`, `role`, `roll_number`, `department`, `section`, `semester`, `password`

- `role` must be `student`, `teacher`, or `admin`
- `password` is optional — a random one is generated if blank
- Duplicate emails are skipped

### Admin — Bulk Subject Upload
Columns: `name`, `code`, `department`, `semester`, `teacher_email`

- `teacher_email` auto-assigns the subject to that teacher

### Admin / Teacher — Timetable Upload
Columns: `subject_code`, `section`, `day`, `start_time`, `end_time`, `room`

- `day` must be Monday–Friday
- `start_time` / `end_time` format: `HH:MM`
- Overlapping slots for the same section+day are rejected with a clear message
- Enrolled students are notified automatically

### Teacher — Student Upload + Enrollment
Columns: `roll_number`, `full_name`, `email`, `department`, `section`, `semester`

- Creates student accounts if they don't exist
- Enrolls them into the selected subject+section
- Sends each student a notification

---

## Key Services

### Face Recognition (`services/face_recognition_service.py`)

No `dlib` required — pure OpenCV + scikit-learn.

**Pipeline:** Haar Cascade detection → quality validation (size, aspect ratio, eye check, brightness) → multi-feature embedding (histogram + LBP + edge + texture + geometric, ~400-d) → cosine (70%) + Euclidean (30%) similarity matching, threshold 0.75

**Enrollment:** 3–15 photos averaged → stored in Supabase `faces` table as JSONB

**Recognition:** 10-second timeout via `concurrent.futures.ThreadPoolExecutor`

### Geo-Fencing (`services/geofence_service.py`)
Haversine distance via `geopy`. Configurable radius (default 500m). Skips gracefully if no fences configured.

### QR Attendance (`services/qr_service.py`)
TOTP tokens, 60-second validity, `valid_window=1` for clock skew. Per-session secrets prevent reuse.

### AI Agent (`services/ai_agent.py`)
Model: `gemini-2.5-flash`. Generates 5 recommendations per free period. Prioritizes subjects with score < 60%. Silent fallback to rule-based engine on API failure.

### Reports (`services/report_service.py`)
PDF via `fpdf2`, Excel via `openpyxl`. Filename: `attendance_{code}_{from}_{to}.{ext}`

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | [Streamlit](https://streamlit.io) |
| Backend | Python 3.10+ |
| Database | [Supabase](https://supabase.com) (PostgreSQL + Auth + RLS) |
| Face Recognition | OpenCV + scikit-learn (Haar Cascade + multi-feature embeddings) |
| Geo-Fencing | `geopy` |
| QR Codes | `qrcode` + `pyzbar` + `pyotp` |
| AI | Google Gemini API (`gemini-2.5-flash`) |
| PDF Reports | `fpdf2` |
| Excel | `openpyxl` |
| Charts | `plotly` |
| Testing | `pytest` + `hypothesis` |
