# tests/test_parallel.py
"""Tests for parallel client processing."""

from openpyxl import Workbook, load_workbook

from core.file_processor import FileProcessor


def _make_clients(folder, count):
    for i in range(count):
        name = f"Client{i:02d}"
        gstr = Workbook()
        gstr.active.title = "GSTR-2B"
        gstr.save(folder / f"GSTR2B-{name}-Delhi-Jul 2025.xlsx")
        ims = Workbook()
        ims.active.title = "IMS"
        ims.active["A1"] = f"data-{name}"
        ims.save(folder / f"ImsReco-{name}-Delhi-Jul 2025.xlsx")


def test_all_clients_processed_and_report_order_stable(tmp_path):
    """6 clients: every output produced, report rows in sorted client order,
    and each merged file contains its own client's IMS data."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_clients(tmp_path, 6)
    progress = []

    result = FileProcessor().process_files(
        str(tmp_path), "Jul", "2025",
        progress_callback=lambda cur, tot, msg: progress.append((cur, tot)),
    )

    assert result.success, result.message
    summary = result.details['summary']
    assert summary.files_processed == 6
    assert summary.files_with_errors == 0

    processed = result.output_path / "Processed Files"
    for i in range(6):
        name = f"Client{i:02d}"
        out = processed / f"GSTR2B-{name}-Delhi-Jul 2025.xlsx"
        assert out.exists()
        wb = load_workbook(out)
        assert wb["IMS"]["A1"].value == f"data-{name}"  # no cross-client mixups

    # Report rows are in deterministic sorted order regardless of completion order
    report_wb = load_workbook(result.details['report_path'])
    detail = report_wb["Detailed Report"]
    names = [detail.cell(row=r, column=1).value for r in range(2, 8)]
    assert names == sorted(names)

    # Progress reported once per client with a consistent total
    assert len(progress) == 6
    assert all(total == 6 for _, total in progress)
