# tests/test_report_order.py
"""Tests for chronological ordering and numeric cells in generated reports."""

from openpyxl import load_workbook

from core.models import ReportData, SummaryData
from core.report_generator import ReportGenerator


def _comparison_dict(month: str, year: str, gstr_count: int) -> dict:
    return {
        'month': month,
        'year': year,
        'period': f"{month} {year}",
        'file_path': '',
        'clients_with_gstr2b': gstr_count,
        'clients_with_ims': gstr_count,
        'clients_with_both': gstr_count,
        'files_processed': gstr_count,
        'files_created': 0,
        'files_with_errors': 0,
        'extra_files': 0,
        'clients': [],
        'error_patterns': [],
    }


def _make_report(tmp_path, comparison_dicts):
    report_path = tmp_path / "report.xlsx"
    data = ReportData(
        client_data=[],
        summary=SummaryData(),
        extra_files=[],
        month_year="Jul 2025",
        comparison_data=comparison_dicts,
    )
    ReportGenerator().create_detailed_report(report_path, data)
    return load_workbook(report_path)


def test_monthly_trends_rows_chronological(tmp_path):
    """Periods must appear May, Jun, Jul — not in alphabetical or selection order."""
    wb = _make_report(tmp_path, [
        _comparison_dict("Jul", "2025", 25),
        _comparison_dict("May", "2025", 10),
        _comparison_dict("Jun", "2025", 20),
    ])
    sheet = wb["Monthly Trends"]
    periods = [sheet.cell(row=r, column=1).value for r in (2, 3, 4)]
    assert periods == ["May 2025", "Jun 2025", "Jul 2025"]


def test_executive_growth_uses_chronologically_previous_period(tmp_path):
    """'vs prev month' must compare Jul against Jun, regardless of selection order."""
    wb = _make_report(tmp_path, [
        _comparison_dict("Jun", "2025", 20),
        _comparison_dict("May", "2025", 10),
        _comparison_dict("Jul", "2025", 25),
    ])
    sheet = wb["Executive Dashboard"]
    labels = {sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=2).value
              for r in range(1, 15)}
    assert labels["Client Growth (vs prev month)"] == "+5"


def test_executive_current_period_is_the_processed_month(tmp_path):
    """Even when a chronologically LATER report is selected for comparison,
    the Executive Dashboard must treat the processed month (month_year) as
    current — not whatever sorts last."""
    wb = _make_report(tmp_path, [
        _comparison_dict("May", "2025", 10),
        _comparison_dict("Jul", "2025", 25),   # the current run (month_year)
        _comparison_dict("Aug", "2025", 100),  # later comparison file
    ])
    sheet = wb["Executive Dashboard"]
    labels = {sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=2).value
              for r in range(1, 15)}
    assert labels["Current Period"] == "Jul 2025"
    assert labels["Client Growth (vs prev month)"] == "+15"  # Jul(25) - May(10)


def test_efficiency_rates_are_numeric(tmp_path):
    """Success/error rates must be numbers so the charts can plot them."""
    wb = _make_report(tmp_path, [
        _comparison_dict("Jun", "2025", 20),
        _comparison_dict("Jul", "2025", 25),
    ])
    sheet = wb["Efficiency Dashboard"]
    assert isinstance(sheet.cell(row=2, column=3).value, (int, float))
    assert isinstance(sheet.cell(row=2, column=4).value, (int, float))
