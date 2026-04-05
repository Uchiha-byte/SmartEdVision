-- SmartEdVision — Row Level Security Policies
-- Migration: 002_rls_policies.sql
-- Enables RLS and creates access policies for profiles, attendance, and recommendations.
-- Requirements: 14.1, 14.2, 14.3

-- ============================================================
-- Enable RLS on protected tables
-- ============================================================
ALTER TABLE profiles        ENABLE ROW LEVEL SECURITY;
ALTER TABLE attendance      ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendations ENABLE ROW LEVEL SECURITY;

-- ============================================================
-- profiles policies
-- ============================================================

-- Users can only read their own profile row
CREATE POLICY "own_profile" ON profiles
  FOR SELECT
  USING (auth.uid() = id);

-- ============================================================
-- attendance policies
-- ============================================================

-- Students can only read their own attendance records
CREATE POLICY "student_own_attendance" ON attendance
  FOR SELECT
  USING (auth.uid() = student_id);

-- Teachers can read attendance records for subjects they teach
CREATE POLICY "teacher_class_attendance" ON attendance
  FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM subjects
      WHERE subjects.id = attendance.subject_id
        AND subjects.teacher_id = auth.uid()
    )
  );

-- ============================================================
-- recommendations policies
-- ============================================================

-- Students can read and update their own recommendations
CREATE POLICY "student_own_recommendations" ON recommendations
  FOR ALL
  USING (auth.uid() = student_id);
