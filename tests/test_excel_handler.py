# tests/test_excel_handler.py
"""Tests for ExcelHandler sheet copying and creation guards."""

from openpyxl import Workbook, load_workbook

from core.excel_handler import ExcelHandler


def test_create_from_ims_without_ims_sheet_fails(tmp_path):
    """Missing IMS sheet must be an error, not a silent template-data carryover."""
    template = Workbook()
    template.active.title = "Overview"
    ims_sheet = template.create_sheet("IMS")
    ims_sheet.cell(row=1, column=1, value="OTHER CLIENT DATA")
    template_path = tmp_path / "GSTR2B-Beta-Delhi-Jul 2025.xlsx"
    template.save(template_path)

    ims_wb = Workbook()
    ims_wb.active.title = "Overview"  # no "IMS" sheet
    ims_path = tmp_path / "ImsReco-Alpha-Delhi-Jul 2025.xlsx"
    ims_wb.save(ims_path)

    result = ExcelHandler().create_gstr2b_from_ims(
        ims_path, tmp_path, "Jul", "2025", template_path
    )
    assert not result.success
    assert result.error_code == "ims_sheet_missing"


def test_copy_sheet_with_merged_cells_does_not_crash(tmp_path):
    """Copying a sheet containing merged cells must succeed and keep the merge."""
    source = Workbook()
    sheet = source.active
    sheet.title = "IMS"
    sheet["A1"] = "Merged header"
    sheet["C1"] = "Plain"
    sheet.merge_cells("A1:B1")

    target = Workbook()
    copied = ExcelHandler().copy_sheet_with_formatting(source, "IMS", target, "IMS")

    assert copied["A1"].value == "Merged header"
    assert copied["C1"].value == "Plain"
    assert "A1:B1" in [str(r) for r in copied.merged_cells.ranges]

    out = tmp_path / "out.xlsx"
    target.save(out)
    reloaded = load_workbook(out)
    assert reloaded["IMS"]["A1"].value == "Merged header"
