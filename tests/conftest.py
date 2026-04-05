"""
Shared pytest fixtures and configuration for SmartEdVision tests.
"""
import pytest


@pytest.fixture
def sample_student_id():
    return "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def sample_teacher_id():
    return "00000000-0000-0000-0000-000000000002"


@pytest.fixture
def sample_admin_id():
    return "00000000-0000-0000-0000-000000000003"
