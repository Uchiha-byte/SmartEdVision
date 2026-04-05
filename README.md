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
- [User Roles & Pages](#user-roles--pages)
- [Key Services](#key-services)
- [Tech Stack](#tech-stack)

---

## Features

| Feature | Description |
|---|---|
| Face Recognition Attendance | Students mark attendance via webcam; identity verified with 128-d face encodings |
| QR Code Attendance | Time-limited TOTP QR codes as a backup method |
| Geo-Fencing | Attendance only accepted within campus boundaries |
| AI Recommendations | Google Gemini generates 5 personalized learning tasks during free periods |
| AI Chat | Students ask academic/career questions and get context-aware answers |
| Timetable Management | Admins create schedules; students/teachers view their daily timetable |
| Attendance Reports | PDF and Excel reports downloadable by teachers and admins |
| Notifications | In-app alerts for low attendance and new AI recommendations |
| Role-Based Access | Student / Teacher / Admin dashboards with enforced page-level guards |

---

## Architecture

```
Browser
  └── Streamlit App (app.py + pages/)
        └── Python Service Layer (services/)
              ├── auth_service.py       — Supabase Auth
              ├── face_recognition_service.py — face_recognition + OpenCV
              ├── geofence_service.py   — geopy Haversine
              ├── qr_service.py         — qrcode + pyotp TOTP
              ├── attendance_service.py — attendance CRUD + notifications
              ├── timetable_service.py  — free period detection
              ├── ai_agent.py           — Google Gemini + fallback engine
              └── report_service.py     — fpdf2 + openpyxl
                    └── Supabase (PostgreSQL + RLS + Auth)
                          └── External APIs: Gemini, Browser GPS
```

---

## Project Structure

```
.
├── app.py                          # Entry point — login / register page
├── pages/
│   ├── 1_Dashboard.py              # Role-aware dashboard
│   ├── 2_Attendance.py             # Face + QR attendance
│   ├── 3_AI_Tasks.py               # AI recommendations + chat
│   ├── 4_Timetable.py              # Schedule view + admin CRUD
│   ├── 5_Reports.py                # PDF / Excel downloads (teacher/admin)
│   ├── 6_Admin.py                  # User management + geo-fence config
│   └── 9_Teacher_QR.py             # QR generation + manual attendance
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
│   ├── supabase_client.py          # Singleton Supabase client
│   └── helpers.py                  # require_auth() / require_role() guards
├── supabase/
│   └── migrations/
│       ├── 001_initial_schema.sql  # All 10 tables
│       └── 002_rls_policies.sql    # Row Level Security policies
├── tests/
│   ├── unit/
│   │   ├── test_timetable_service.py
│   │   └── test_report_service.py
│   └── integration/                # Requires live Supabase connection
├── requirements.txt
└── .env.example
```

---

## Prerequisites

- **Python 3.10+**
- **pip** or a virtual environment manager
- A **Supabase** project (free tier works) — [supabase.com](https://supabase.com)
- A **Google Gemini API key** (free tier: 15 RPM, 1M tokens/day) — [aistudio.google.com](https://aistudio.google.com)
- **CMake** and a C++ compiler — required by the `face_recognition` / `dlib` library
  - Windows: install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the "Desktop development with C++" workload
  - macOS: `xcode-select --install`
  - Linux: `sudo apt-get install build-essential cmake`
- **libzbar** — required by `pyzbar` for QR decoding
  - Windows: included automatically via the `pyzbar` wheel
  - macOS: `brew install zbar`
  - Linux: `sudo apt-get install libzbar0`

---

## Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd SmartEdVision
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note on `face_recognition`:** This package depends on `dlib`, which compiles from source. The build can take 5–15 minutes. Make sure CMake and a C++ compiler are installed first (see Prerequisites).

---

## Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-role-key
GEMINI_API_KEY=your-gemini-api-key
```

| Variable | Where to find it |
|---|---|
| `SUPABASE_URL` | Supabase Dashboard → Project Settings → API → Project URL |
| `SUPABASE_ANON_KEY` | Supabase Dashboard → Project Settings → API → `anon` `public` key |
| `SUPABASE_SERVICE_KEY` | Supabase Dashboard → Project Settings → API → `service_role` key |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) |

> **Security:** Never commit `.env` to version control. It is already in `.gitignore`.

---

## Database Setup

Run the two SQL migration files in your Supabase project's SQL Editor in order:

1. Open your Supabase project → **SQL Editor**
2. Paste and run `supabase/migrations/001_initial_schema.sql` — creates all 10 tables
3. Paste and run `supabase/migrations/002_rls_policies.sql` — enables Row Level Security

### Tables created

| Table | Purpose |
|---|---|
| `profiles` | User profiles extending Supabase Auth |
| `faces` | 128-d face encodings per student |
| `subjects` | Course/subject definitions |
| `timetable` | Class schedule entries |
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

The app opens at `http://localhost:8501` by default.

### First-time setup

1. Register an **admin** account via the Register tab
2. Log in as admin and navigate to **Admin → Geo-Fence Configuration** to set your campus boundary
3. Navigate to **Timetable** to create subjects and schedule entries
4. Register **teacher** and **student** accounts
5. Students should enroll their face via the Attendance page before using face recognition

---

## Running Tests

### Unit + property tests (no external services required)

```bash
pytest tests/unit/ -v --hypothesis-seed=0
```

### Integration tests (requires live Supabase connection)

```bash
pytest tests/integration/ -v
```

> Integration tests are currently stubs. They require a configured `.env` with valid Supabase credentials.

---

## User Roles & Pages

| Page | Student | Teacher | Admin |
|---|:---:|:---:|:---:|
| Dashboard | ✅ | ✅ | ✅ |
| Attendance (mark) | ✅ | ❌ | ❌ |
| AI Tasks | ✅ | ❌ | ❌ |
| Timetable (view) | ✅ | ✅ | ✅ |
| Timetable (edit) | ❌ | ❌ | ✅ |
| Reports | ❌ | ✅ | ✅ |
| Admin Panel | ❌ | ❌ | ✅ |
| Teacher QR | ❌ | ✅ | ❌ |

---

## Key Services

### Face Recognition (`services/face_recognition_service.py`)
- Enrollment: 3–5 photos → average 128-d encoding stored in DB
- Recognition: Euclidean distance comparison, threshold 0.6
- Confidence score: `(1 - distance) × 100`
- 10-second timeout via `concurrent.futures.ThreadPoolExecutor`

### Geo-Fencing (`services/geofence_service.py`)
- Haversine distance via `geopy`
- Configurable campus radius (default 500m)
- Skips check gracefully if no fences are configured

### QR Attendance (`services/qr_service.py`)
- TOTP tokens with 60-second validity (`pyotp`)
- `valid_window=1` allows ±60s clock skew tolerance
- Per-session secrets prevent token reuse

### AI Agent (`services/ai_agent.py`)
- Model: `gemini-1.5-flash`
- Generates exactly 5 personalized recommendations per free period
- Prioritizes subjects with score < 60%
- Silent fallback to rule-based engine on any API failure

### Reports (`services/report_service.py`)
- PDF via `fpdf2` with header, table, and summary row
- Excel via `openpyxl` with bold headers and summary row
- Filename format: `attendance_{subject_code}_{from}_{to}.{ext}`

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | [Streamlit](https://streamlit.io) |
| Backend | Python 3.10+ |
| Database | [Supabase](https://supabase.com) (PostgreSQL) |
| Auth | Supabase Auth (JWT) |
| Face Recognition | `face_recognition` + `dlib` + OpenCV |
| Geo-Fencing | `geopy` |
| QR Codes | `qrcode` + `pyzbar` + `pyotp` |
| AI | Google Gemini API (`gemini-1.5-flash`) |
| PDF Reports | `fpdf2` |
| Excel Reports | `openpyxl` |
| Charts | `plotly` |
| Testing | `pytest` + `hypothesis` |
