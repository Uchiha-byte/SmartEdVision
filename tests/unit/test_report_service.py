"""
Unit tests for services/report_service.py

Tests cover:
- get_report_filename() pure function
- generate_pdf_report() structure and error handling
- generate_excel_report() structure and error handling
- Property 17: Report filename format

Requirements: 11.1, 11.2, 11.3, 11.4
"""
import sys
import types
import io
import pytest
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st

# ---------------------------------------------------------------------------
# Stub out supabase and dotenv before importing the service
# ---------------------------------------------------------------------------
_fake_supabase = types.ModuleType("supabase")
_fake_supabase.create_client = MagicMock()
_fake_supabase.Client = object
sys.modules.setdefault("supabase", _fake_supabase)

_fake_dotenv = types.ModuleType("dotenv")
_fake_dotenv.load_dotenv = lambda: None
sys.modules.setdefault("dotenv", _fake_dotenv)

from services.report_service import (  # noqa: E402
    get_report_filename,
    generate_pdf_report,
    generate_excel_report,
)


# ---------------------------------------------------------------------------
# get_report_filename — pure function
# ---------------------------------------------------------------------------

class TestGetReportFilename:
    def test_basic_pdf(self):
        result = get_report_filename("CS101", "2024-01-01", "2024-01-31", "pdf")
        assert result == "attendance_CS101_2024-01-01_2024-01-31.pdf"

    def test_basic_xlsx(self):
        result = get_report_filename("MATH202", "2024-03-01", "2024-03-15", "xlsx")
        assert result == "attendance_MATH202_2024-03-01_2024-03-15.xlsx"

    def test_extension_preserved(self):
        result = get_report_filename("PHY301", "2024-06-01", "2024-06-30", "csv")
        assert result.endswith(".csv")

    def test_subject_code_in_filename(self):
        result = get_report_filename("ENG404", "2024-01-01", "2024-12-31", "pdf")
        assert "ENG404" in result

    def test_dates_in_filename(self):
        result = get_report_filename("CS101", "2024-02-01", "2024-02-28", "pdf")
        assert "2024-02-01" in result
        assert "2024-02-28" in result


# ---------------------------------------------------------------------------
# Property 17: Report filename format
# Feature: smart-ed-vision, Property 17: Report filename format
# ---------------------------------------------------------------------------

@given(
    subject_code=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"))),
    from_date=st.dates().map(str),
    to_date=st.dates().map(str),
    ext=st.sampled_from(["pdf", "xlsx", "csv"]),
)
@settings(max_examples=100)
def test_report_filename_format_property(subject_code, from_date, to_date, ext):
    """
    **Validates: Requirements 11.3**

    For any subject code, from-date, to-date, and extension, the generated
    filename must match the pattern attendance_{code}_{from}_{to}.{ext}.
    """
    result = get_report_filename(subject_code, from_date, to_date, ext)
    expected = f"attendance_{subject_code}_{from_date}_{to_date}.{ext}"
    assert result == expected


# ---------------------------------------------------------------------------
# Helpers for mocking DB calls
# ---------------------------------------------------------------------------

def _make_mock_client(records, subject_name="Algorithms", subject_code="CS301"):
    """Return a mock Supabase client that returns the given attendance records."""
    mock_client = MagicMock()

    # subjects query chain: .table().select().eq().single().execute()
    subject_chain = MagicMock()
    subject_chain.execute.return_value = MagicMock(
        data={"name": subject_name, "code": subject_code}
    )
    mock_client.table.return_value.select.return_value.eq.return_value.single.return_value = subject_chain

    # attendance query chain: .table().select().eq().gte().lte().order().execute()
    attendance_chain = MagicMock()
    attendance_chain.execute.return_value = MagicMock(data=records)
    (
        mock_client.table.return_value
        .select.return_value
        .eq.return_value
        .gte.return_value
        .lte.return_value
        .order.return_value
    ) = attendance_chain

    return mock_client


SAMPLE_RECORDS = [
    {
        "student_id": "uuid-1",
        "date": "2024-01-10",
        "status": "Present",
        "method": "face",
        "confidence_score": 92.5,
        "profiles": {"full_name": "Alice Smith"},
    },
    {
        "student_id": "uuid-2",
        "date": "2024-01-10",
        "status": "Absent",
        "method": "manual",
        "confidence_score": None,
        "profiles": {"full_name": "Bob Jones"},
    },
]


# ---------------------------------------------------------------------------
# generate_pdf_report
# ---------------------------------------------------------------------------

class TestGeneratePdfReport:
    def test_returns_bytes(self):
        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_pdf_report(1, "2024-01-01", "2024-01-31")
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_pdf_magic_bytes(self):
        """PDF files start with %PDF."""
        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_pdf_report(1, "2024-01-01", "2024-01-31")
        assert result[:4] == b"%PDF"

    def test_raises_value_error_when_no_records(self):
        with patch("services.report_service.get_client", return_value=_make_mock_client([])):
            with pytest.raises(ValueError, match="No attendance records found"):
                generate_pdf_report(1, "2024-01-01", "2024-01-31")

    def test_pdf_contains_subject_name(self):
        """The PDF bytes should contain the subject name in the decompressed stream."""
        import zlib, re

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS, subject_name="Algorithms")):
            result = generate_pdf_report(1, "2024-01-01", "2024-01-31")

        # Decompress all FlateDecode streams and search for the text
        streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", result, re.DOTALL)
        decompressed = ""
        for s in streams:
            try:
                decompressed += zlib.decompress(s).decode("latin-1", errors="ignore")
            except Exception:
                pass
        assert "Algorithms" in decompressed

    def test_pdf_contains_subject_code(self):
        """The PDF bytes should contain the subject code in the decompressed stream."""
        import zlib, re

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS, subject_code="CS301")):
            result = generate_pdf_report(1, "2024-01-01", "2024-01-31")

        streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", result, re.DOTALL)
        decompressed = ""
        for s in streams:
            try:
                decompressed += zlib.decompress(s).decode("latin-1", errors="ignore")
            except Exception:
                pass
        assert "CS301" in decompressed


# ---------------------------------------------------------------------------
# generate_excel_report
# ---------------------------------------------------------------------------

class TestGenerateExcelReport:
    def test_returns_bytes(self):
        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_xlsx_magic_bytes(self):
        """xlsx files are ZIP archives starting with PK."""
        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")
        assert result[:2] == b"PK"

    def test_raises_value_error_when_no_records(self):
        with patch("services.report_service.get_client", return_value=_make_mock_client([])):
            with pytest.raises(ValueError, match="No attendance records found"):
                generate_excel_report(1, "2024-01-01", "2024-01-31")

    def test_excel_contains_expected_columns(self):
        """The workbook should contain the expected column headers."""
        from openpyxl import load_workbook

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")

        wb = load_workbook(io.BytesIO(result))
        ws = wb.active
        # Collect all cell values
        all_values = [cell.value for row in ws.iter_rows() for cell in row if cell.value]
        assert "Student Name" in all_values
        assert "Date" in all_values
        assert "Status" in all_values
        assert "Method" in all_values
        assert "Confidence Score" in all_values

    def test_excel_contains_student_names(self):
        """Student names from records should appear in the workbook."""
        from openpyxl import load_workbook

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")

        wb = load_workbook(io.BytesIO(result))
        ws = wb.active
        all_values = [cell.value for row in ws.iter_rows() for cell in row if cell.value]
        assert "Alice Smith" in all_values
        assert "Bob Jones" in all_values

    def test_excel_contains_summary_row(self):
        """A summary row with present/absent counts should be present."""
        from openpyxl import load_workbook

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")

        wb = load_workbook(io.BytesIO(result))
        ws = wb.active
        all_values = [str(cell.value) for row in ws.iter_rows() for cell in row if cell.value]
        # Summary cells contain "Total Present" and "Total Absent"
        assert any("Total Present" in v for v in all_values)
        assert any("Total Absent" in v for v in all_values)

    def test_excel_header_row_is_bold(self):
        """The column header row should have bold formatting."""
        from openpyxl import load_workbook

        with patch("services.report_service.get_client", return_value=_make_mock_client(SAMPLE_RECORDS)):
            result = generate_excel_report(1, "2024-01-01", "2024-01-31")

        wb = load_workbook(io.BytesIO(result))
        ws = wb.active
        # Find the row containing "Student Name"
        header_row = None
        for row in ws.iter_rows():
            for cell in row:
                if cell.value == "Student Name":
                    header_row = row
                    break
            if header_row:
                break

        assert header_row is not None, "Header row not found"
        # All non-empty cells in the header row should be bold
        for cell in header_row:
            if cell.value:
                assert cell.font.bold, f"Cell {cell.coordinate} should be bold"
