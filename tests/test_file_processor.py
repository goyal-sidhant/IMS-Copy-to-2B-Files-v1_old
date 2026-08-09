# tests/test_file_processor.py
"""Tests for FileProcessor logic fixes."""

import threading
from pathlib import Path

from openpyxl import Workbook

from core.file_processor import FileProcessor
from core.models import SummaryData, ClientInfo


def test_hyphenated_client_name_preserved(tmp_path):
    """Client names containing hyphens must not be truncated in reports."""
    processor = FileProcessor()
    info = processor._process_single_client(
        "A-One Traders-Delhi", {}, {}, tmp_path, tmp_path, "Jul", "2025", None
    )
    assert info.name == "A-One Traders"
    assert info.state == "Delhi"


def test_warning_not_counted_as_error():
    """A GSTR-only client (Warning) counts as processed, not as an error."""
    processor = FileProcessor()
    summary = SummaryData()
    client = ClientInfo(name="X", state="Delhi", has_gstr2b=True, has_ims=False,
                        issue_type="Warning")
    processor._update_summary(summary, client)
    assert summary.files_processed == 1
    assert summary.files_with_errors == 0


def test_error_counted_only_as_error():
    processor = FileProcessor()
    summary = SummaryData()
    client = ClientInfo(name="X", state="Delhi", has_gstr2b=True, has_ims=True,
                        issue_type="Error")
    processor._update_summary(summary, client)
    assert summary.files_with_errors == 1
    assert summary.files_processed == 0


def test_ims_duplicates_prefer_numbered_copy():
    """Duplicate IMS files must resolve like GSTR-2B duplicates: prefer the (N) copy."""
    processor = FileProcessor()
    files = [
        Path("ImsReco-Alpha-Delhi-Jul 2025 (1).xlsx"),
        Path("ImsReco-Alpha-Delhi-Jul 2025.xlsx"),
    ]
    ims_map = processor._organize_ims_files(files)
    assert ims_map["Alpha-Delhi"].name == "ImsReco-Alpha-Delhi-Jul 2025 (1).xlsx"


def test_parse_comparison_files_reports_failures(tmp_path):
    """Unreadable comparison files must be reported, not silently dropped."""
    processor = FileProcessor()
    missing = tmp_path / "GSTR-2B Processing Report Jun 2025_x.xlsx"
    parsed, failed = processor._parse_comparison_files([str(missing)])
    assert parsed == []
    assert failed == [missing.name]


def _make_minimal_input_folder(folder: Path) -> None:
    gstr = Workbook()
    gstr.active.title = "GSTR-2B"
    gstr.save(folder / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx")
    ims = Workbook()
    ims.active.title = "IMS"
    ims.save(folder / "ImsReco-Alpha-Delhi-Jul 2025.xlsx")


def test_cancel_event_aborts_processing(tmp_path):
    """A pre-set cancel event must abort processing with a cancelled result."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_minimal_input_folder(tmp_path)
    cancel = threading.Event()
    cancel.set()
    result = FileProcessor().process_files(
        str(tmp_path), "Jul", "2025", cancel_event=cancel
    )
    assert not result.success
    assert result.error_code == "cancelled"
