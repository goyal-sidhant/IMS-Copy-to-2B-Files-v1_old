# tests/test_client_master.py
"""Tests for the client master registry and named missing-client detection."""

from pathlib import Path

from openpyxl import Workbook, load_workbook

from core.client_master import ClientMaster
from core.validators import FileValidator


def _write_master(path: Path, rows):
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Clients"
    sheet.append(["Client Name", "State", "GSTIN", "Active"])
    for row in rows:
        sheet.append(row)
    wb.save(path)


def test_loads_active_clients(tmp_path):
    path = tmp_path / "clients.xlsx"
    _write_master(path, [
        ["Alpha", "Delhi", "07AAAAA0000A1Z5", "Yes"],
        ["Beta", "Haryana", "06BBBBB0000B1Z5", "No"],
        ["Gamma", "Delhi", "", ""],  # blank Active means active
    ])
    master = ClientMaster(path)
    assert master.exists()
    assert master.active_client_keys() == {"Alpha-Delhi", "Gamma-Delhi"}


def test_missing_file_is_empty_master(tmp_path):
    master = ClientMaster(tmp_path / "clients.xlsx")
    assert not master.exists()
    assert master.active_client_keys() == set()


def test_ensure_template_creates_headers(tmp_path):
    path = tmp_path / "clients.xlsx"
    ClientMaster(path).ensure_template()
    wb = load_workbook(path)
    sheet = wb["Clients"]
    headers = [sheet.cell(row=1, column=c).value for c in range(1, 5)]
    assert headers == ["Client Name", "State", "GSTIN", "Active"]


def test_ensure_template_does_not_overwrite(tmp_path):
    path = tmp_path / "clients.xlsx"
    _write_master(path, [["Alpha", "Delhi", "", "Yes"]])
    ClientMaster(path).ensure_template()
    assert ClientMaster(path).active_client_keys() == {"Alpha-Delhi"}


def test_validation_names_missing_clients(tmp_path):
    """With a master, validation must name which active clients lack files."""
    master_path = tmp_path / "clients.xlsx"
    _write_master(master_path, [
        ["Alpha", "Delhi", "", "Yes"],
        ["Beta", "Haryana", "", "Yes"],
        ["Old Client", "Delhi", "", "No"],  # inactive: never reported missing
    ])
    (tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx").touch()

    result = FileValidator().validate_files(
        tmp_path, "Jul", "2025", client_master=ClientMaster(master_path)
    )

    assert result.is_valid  # missing clients warn, they don't block
    joined = "\n".join(result.warnings)
    assert "Beta-Haryana" in joined
    assert "Old Client" not in joined


def test_excel_boolean_false_and_zero_deactivate(tmp_path):
    """Excel coerces FALSE/0 to non-string cell values; they must deactivate."""
    path = tmp_path / "clients.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Clients"
    sheet.append(["Client Name", "State", "GSTIN", "Active"])
    sheet.append(["Boolfalse", "Delhi", "", False])
    sheet.append(["Zero", "Delhi", "", 0])
    sheet.append(["Yes", "Delhi", "", True])
    wb.save(path)

    assert ClientMaster(path).active_client_keys() == {"Yes-Delhi"}


def test_register_edits_picked_up_without_restart(tmp_path):
    """The register exists to be edited between runs — no session-long cache."""
    path = tmp_path / "clients.xlsx"
    _write_master(path, [["Alpha", "Delhi", "", "Yes"]])
    master = ClientMaster(path)
    assert master.active_client_keys() == {"Alpha-Delhi"}

    _write_master(path, [["Alpha", "Delhi", "", "Yes"],
                         ["Beta", "Delhi", "", "Yes"]])
    assert master.active_client_keys() == {"Alpha-Delhi", "Beta-Delhi"}


def test_deactivated_client_with_files_reported_distinctly(tmp_path):
    """Files for a deactivated registered client must not be called 'not in
    the register' — that's factually wrong."""
    master_path = tmp_path / "clients.xlsx"
    _write_master(master_path, [["Old Client", "Delhi", "", "No"]])
    (tmp_path / "GSTR2B-Old Client-Delhi-Jul 2025.xlsx").touch()

    result = FileValidator().validate_files(
        tmp_path, "Jul", "2025", client_master=ClientMaster(master_path)
    )
    joined = "\n".join(result.warnings)
    assert "deactivated" in joined.lower()
    assert "not in the register" not in joined


def test_ims_only_client_not_flagged_as_missing_gstr(tmp_path):
    """IMS-only clients get a GSTR-2B created automatically — the register
    warnings must not tell the user their GSTR-2B is 'missing'."""
    master_path = tmp_path / "clients.xlsx"
    _write_master(master_path, [["Alpha", "Delhi", "", "Yes"]])
    (tmp_path / "ImsReco-Alpha-Delhi-Jul 2025.xlsx").touch()

    result = FileValidator().validate_files(
        tmp_path, "Jul", "2025", client_master=ClientMaster(master_path)
    )
    joined = "\n".join(result.warnings)
    assert "GSTR-2B missing for" not in joined


def test_validator_reads_register_exactly_once(tmp_path):
    """Both key sets must come from ONE snapshot — two separate reads can
    tear if Excel is mid-save of clients.xlsx."""
    master_path = tmp_path / "clients.xlsx"
    _write_master(master_path, [["Alpha", "Delhi", "", "Yes"]])
    (tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx").touch()

    class CountingMaster(ClientMaster):
        loads = 0

        def records(self):
            CountingMaster.loads += 1
            return super().records()

    master = CountingMaster(master_path)
    FileValidator().validate_files(tmp_path, "Jul", "2025", client_master=master)
    assert CountingMaster.loads == 1


def test_validation_flags_unknown_clients(tmp_path):
    """Files for clients not in the master are surfaced as unknown."""
    master_path = tmp_path / "clients.xlsx"
    _write_master(master_path, [["Alpha", "Delhi", "", "Yes"]])
    (tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx").touch()
    (tmp_path / "GSTR2B-Stranger-Delhi-Jul 2025.xlsx").touch()

    result = FileValidator().validate_files(
        tmp_path, "Jul", "2025", client_master=ClientMaster(master_path)
    )
    joined = "\n".join(result.warnings)
    assert "Stranger-Delhi" in joined
