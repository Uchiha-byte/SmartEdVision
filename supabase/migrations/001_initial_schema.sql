-- SmartEdVision — Initial Database Schema
-- Migration: 001_initial_schema.sql
-- Creates all 10 tables with constraints, FOREIGN KEYs, DEFAULT values, and UNIQUE indexes.
-- Requirements: 3.8, 4.9, 14.1

-- ============================================================
-- 1. profiles — extends auth.users
-- ============================================================
CREATE TABLE profiles (
    id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name       TEXT NOT NULL,
    roll_number     TEXT,
    role            TEXT NOT NULL CHECK (role IN ('student', 'teacher', 'admin')),
    department      TEXT,
    semester        INTEGER,
    section         TEXT,
    email           TEXT,
    interests       TEXT[],
    career_goal     TEXT,
    learning_style  TEXT DEFAULT 'visual',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- 2. faces — 128-d face encodings per student
-- ============================================================
CREATE TABLE faces (
    id          BIGSERIAL PRIMARY KEY,
    user_id     UUID REFERENCES profiles(id) ON DELETE CASCADE,
    encoding    JSONB NOT NULL,   -- float[128] stored as JSON array
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- 3. subjects
-- ============================================================
CREATE TABLE subjects (
    id          BIGSERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    code        TEXT UNIQUE NOT NULL,
    department  TEXT,
    semester    INTEGER,
    teacher_id  UUID REFERENCES profiles(id)
);

-- ============================================================
-- 4. timetable
-- ============================================================
CREATE TABLE timetable (
    id          BIGSERIAL PRIMARY KEY,
    subject_id  BIGINT REFERENCES subjects(id),
    section     TEXT NOT NULL,
    day         TEXT NOT NULL,        -- 'Monday' .. 'Friday'
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    room_number TEXT
);

-- ============================================================
-- 5. attendance
-- UNIQUE constraint on (student_id, subject_id, date, timetable_id)
-- prevents duplicate attendance records (Requirements 3.8, 4.9)
-- ============================================================
CREATE TABLE attendance (
    id               BIGSERIAL PRIMARY KEY,
    student_id       UUID REFERENCES profiles(id),
    subject_id       BIGINT REFERENCES subjects(id),
    timetable_id     BIGINT REFERENCES timetable(id),
    date             DATE NOT NULL,
    status           TEXT NOT NULL CHECK (status IN ('Present', 'Absent', 'Late')),
    method           TEXT NOT NULL CHECK (method IN ('face', 'qr', 'manual')),
    confidence_score REAL,
    latitude         REAL,
    longitude        REAL,
    marked_at        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(student_id, subject_id, date, timetable_id)
);

-- ============================================================
-- 6. qr_sessions
-- UNIQUE constraint on session_id ensures no duplicate sessions
-- ============================================================
CREATE TABLE qr_sessions (
    id           BIGSERIAL PRIMARY KEY,
    session_id   TEXT UNIQUE NOT NULL,
    teacher_id   UUID REFERENCES profiles(id),
    subject_id   BIGINT REFERENCES subjects(id),
    timetable_id BIGINT REFERENCES timetable(id),
    token        TEXT NOT NULL,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    expires_at   TIMESTAMPTZ NOT NULL,
    is_active    BOOLEAN DEFAULT TRUE
);

-- ============================================================
-- 7. geo_fence
-- ============================================================
CREATE TABLE geo_fence (
    id                BIGSERIAL PRIMARY KEY,
    name              TEXT NOT NULL,
    center_latitude   REAL NOT NULL,
    center_longitude  REAL NOT NULL,
    radius_meters     REAL NOT NULL DEFAULT 500,
    is_active         BOOLEAN DEFAULT TRUE
);

-- ============================================================
-- 8. recommendations
-- ============================================================
CREATE TABLE recommendations (
    id                BIGSERIAL PRIMARY KEY,
    student_id        UUID REFERENCES profiles(id),
    title             TEXT NOT NULL,
    description       TEXT,
    type              TEXT CHECK (type IN ('revision','quiz','coding','reading','skill_building')),
    subject           TEXT,
    estimated_minutes INTEGER,
    priority          TEXT CHECK (priority IN ('high','medium','low')),
    reason            TEXT,
    status            TEXT DEFAULT 'pending' CHECK (status IN ('pending','in_progress','completed','skipped')),
    generated_at      TIMESTAMPTZ DEFAULT NOW(),
    completed_at      TIMESTAMPTZ
);

-- ============================================================
-- 9. student_scores
-- UNIQUE constraint on (student_id, subject_id, assessment_type, date)
-- ============================================================
CREATE TABLE student_scores (
    id              BIGSERIAL PRIMARY KEY,
    student_id      UUID REFERENCES profiles(id),
    subject_id      BIGINT REFERENCES subjects(id),
    assessment_type TEXT,    -- 'quiz' | 'midterm' | 'assignment'
    score           REAL NOT NULL,
    max_score       REAL NOT NULL,
    date            DATE,
    UNIQUE(student_id, subject_id, assessment_type, date)
);

-- ============================================================
-- 10. notifications
-- ============================================================
CREATE TABLE notifications (
    id         BIGSERIAL PRIMARY KEY,
    user_id    UUID REFERENCES profiles(id),
    title      TEXT NOT NULL,
    message    TEXT,
    type       TEXT,    -- 'attendance_warning' | 'recommendation' | 'system'
    is_read    BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
