-- SmartEdVision — Migration 003
-- Adds roll_number to profiles and a timetable overlap prevention index.

ALTER TABLE profiles ADD COLUMN IF NOT EXISTS roll_number TEXT;

-- Unique roll number per department+section combination
CREATE UNIQUE INDEX IF NOT EXISTS idx_profiles_roll_dept_section
    ON profiles (roll_number, department, section)
    WHERE roll_number IS NOT NULL AND role = 'student';

-- Prevent timetable slot overlaps for the same section on the same day
-- (enforced at application level; index aids lookup performance)
CREATE INDEX IF NOT EXISTS idx_timetable_section_day
    ON timetable (section, day, start_time, end_time);
