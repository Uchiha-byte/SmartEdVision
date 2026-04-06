-- SmartEdVision — Migration 004
-- Adds class_enrollments table to link students to subjects/sections.
-- This is the source of truth for "which students are in which class".

-- ============================================================
-- class_enrollments — student ↔ subject+section mapping
-- ============================================================
CREATE TABLE IF NOT EXISTS class_enrollments (
    id          BIGSERIAL PRIMARY KEY,
    student_id  UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    subject_id  BIGINT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    section     TEXT NOT NULL,
    enrolled_at TIMESTAMPTZ DEFAULT NOW(),
    enrolled_by UUID REFERENCES profiles(id),   -- teacher who enrolled them
    UNIQUE(student_id, subject_id, section)
);

CREATE INDEX IF NOT EXISTS idx_enrollments_student  ON class_enrollments(student_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_subject  ON class_enrollments(subject_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_section  ON class_enrollments(subject_id, section);

-- ============================================================
-- timetable: add department + semester columns for richer context
-- ============================================================
ALTER TABLE timetable ADD COLUMN IF NOT EXISTS department TEXT;
ALTER TABLE timetable ADD COLUMN IF NOT EXISTS semester   INTEGER;

-- ============================================================
-- subjects: add section column so a subject can be section-specific
-- ============================================================
ALTER TABLE subjects ADD COLUMN IF NOT EXISTS section TEXT;

-- ============================================================
-- RLS for class_enrollments
-- ============================================================
ALTER TABLE class_enrollments ENABLE ROW LEVEL SECURITY;

-- Students can read their own enrollments
CREATE POLICY "student_own_enrollments" ON class_enrollments
  FOR SELECT USING (auth.uid() = student_id);

-- Teachers can read enrollments for subjects they own
CREATE POLICY "teacher_subject_enrollments" ON class_enrollments
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM subjects
      WHERE subjects.id = class_enrollments.subject_id
        AND subjects.teacher_id = auth.uid()
    )
  );

-- Teachers can insert enrollments for their subjects
CREATE POLICY "teacher_insert_enrollments" ON class_enrollments
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM subjects
      WHERE subjects.id = class_enrollments.subject_id
        AND subjects.teacher_id = auth.uid()
    )
  );

-- ============================================================
-- Fix notifications cascade — add ON DELETE CASCADE if missing
-- (run only if the constraint doesn't already cascade)
-- ============================================================
ALTER TABLE notifications
  DROP CONSTRAINT IF EXISTS notifications_user_id_fkey;

ALTER TABLE notifications
  ADD CONSTRAINT notifications_user_id_fkey
  FOREIGN KEY (user_id) REFERENCES profiles(id) ON DELETE CASCADE;
