# tests/test_analyzer.py
"""Tests for DataAnalyzer parsing and trend ordering."""

from openpyxl import Workbook

from core.analyzer import DataAnalyzer
from core.models import ComparisonData, SummaryData


def test_created_rows_are_not_error_patterns(tmp_path):
    """'Created' is a success outcome and must not appear in error_patterns."""
    wb = Workbook()
    wb.active.title = "Summary"
    detail = wb.create_sheet("Detailed Report")
    detail.append(["Client Name", "State", "GSTR-2B Available", "IMS Reco Available",
                   "Processing Status", "Issue Type"])
    detail.append(["Alpha", "Delhi", "No", "Yes", "Created from IMS", "Created"])
    detail.append(["Beta", "Delhi", "Yes", "Yes", "Failed", "Error"])
    path = tmp_path / "GSTR-2B Processing Report Jun 2025_x.xlsx"
    wb.save(path)

    data = DataAnalyzer().parse_historical_report(path)
    assert data is not None
    assert data.error_patterns == ["Error"]


def test_legacy_report_error_count_recomputed_from_client_rows(tmp_path):
    """Reports generated before the double-count fix carry Warning clients in
    BOTH files_processed and files_with_errors; parsing must recompute the
    counts from the per-client rows so old periods don't show >100% rates."""
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    summary.append(["Processing Summary", "Month/Year: Jun 2025"])
    summary.append(["Files Successfully Processed", 10])
    summary.append(["Files with Errors/Issues", 2])  # legacy double count
    detail = wb.create_sheet("Detailed Report")
    detail.append(["Client Name", "State", "GSTR-2B Available", "IMS Reco Available",
                   "Processing Status", "Issue Type"])
    for i in range(8):
        detail.append([f"Client{i}", "Delhi", "Yes", "Yes", "OK", "None"])
    for i in range(2):
        detail.append([f"Warn{i}", "Delhi", "Yes", "No", "No IMS", "Warning"])
    path = tmp_path / "GSTR-2B Processing Report Jun 2025_x.xlsx"
    wb.save(path)

    data = DataAnalyzer().parse_historical_report(path)
    assert data.metrics.files_with_errors == 0
    assert data.metrics.files_processed == 10


def _comparison(month: str, year: str, gstr: int) -> ComparisonData:
    return ComparisonData(
        month=month, year=year, period=f"{month} {year}", file_path="",
        metrics=SummaryData(clients_with_gstr2b=gstr),
    )


def test_calculate_trends_orders_periods_chronologically():
    trends = DataAnalyzer().calculate_trends([
        _comparison("Jul", "2025", 25),
        _comparison("May", "2025", 10),
        _comparison("Jun", "2025", 20),
    ])
    assert trends['periods'] == ["May 2025", "Jun 2025", "Jul 2025"]
