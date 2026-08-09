# tests/test_manifest.py
"""Tests for the run-manifest sidecar (run data as JSON next to each report)."""

import json

from core.analyzer import DataAnalyzer
from core.models import ReportData, SummaryData, ClientInfo
from core.report_generator import ReportGenerator


def _report_data():
    return ReportData(
        client_data=[
            ClientInfo(name="Alpha", state="Delhi", has_gstr2b=True, has_ims=True,
                       status="ok", issue_type="None"),
            ClientInfo(name="Beta", state="Delhi", has_gstr2b=False, has_ims=True,
                       status="created", issue_type="Created"),
        ],
        summary=SummaryData(clients_with_gstr2b=1, clients_with_ims=2,
                            files_processed=1, files_created=1),
        extra_files=["junk.xlsx"],
        month_year="Jul 2025",
    )


def test_report_writes_manifest_sidecar(tmp_path):
    report_path = tmp_path / "GSTR-2B Processing Report Jul 2025_x.xlsx"
    ReportGenerator().create_detailed_report(report_path, _report_data())

    manifest_path = report_path.with_suffix(".json")
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["period"] == "Jul 2025"
    assert manifest["summary"]["files_processed"] == 1
    assert manifest["summary"]["files_created"] == 1
    assert len(manifest["clients"]) == 2


def test_parse_prefers_manifest_over_excel(tmp_path):
    """When a sidecar exists, its exact numbers win over Excel re-parsing."""
    report_path = tmp_path / "GSTR-2B Processing Report Jul 2025_x.xlsx"
    ReportGenerator().create_detailed_report(report_path, _report_data())

    # Corrupt the sidecar's numbers to prove it is the source being read
    manifest_path = report_path.with_suffix(".json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["summary"]["files_processed"] = 77
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    data = DataAnalyzer().parse_historical_report(report_path)
    assert data.metrics.files_processed == 77
    assert data.period == "Jul 2025"
    assert {c.name for c in data.clients} == {"Alpha", "Beta"}


def test_parse_falls_back_to_excel_without_manifest(tmp_path):
    report_path = tmp_path / "GSTR-2B Processing Report Jul 2025_x.xlsx"
    ReportGenerator().create_detailed_report(report_path, _report_data())
    report_path.with_suffix(".json").unlink()

    data = DataAnalyzer().parse_historical_report(report_path)
    assert data is not None
    assert data.metrics.files_created == 1


def test_parse_falls_back_when_manifest_corrupt(tmp_path):
    report_path = tmp_path / "GSTR-2B Processing Report Jul 2025_x.xlsx"
    ReportGenerator().create_detailed_report(report_path, _report_data())
    report_path.with_suffix(".json").write_text("{not json", encoding="utf-8")

    data = DataAnalyzer().parse_historical_report(report_path)
    assert data is not None
    assert data.metrics.files_created == 1
