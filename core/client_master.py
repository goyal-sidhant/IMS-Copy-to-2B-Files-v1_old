# core/client_master.py
"""Client master registry: a simple clients.xlsx the office maintains.

Columns: Client Name | State | GSTIN | Active
Names/states must match the ones used in file names (GSTR2B-<Name>-<State>-...).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Set

from openpyxl import Workbook, load_workbook

from utils.logger import get_logger

logger = get_logger("client_master")

SHEET_NAME = "Clients"
HEADERS = ["Client Name", "State", "GSTIN", "Active"]


@dataclass
class ClientRecord:
    name: str
    state: str
    gstin: str = ""
    active: bool = True

    @property
    def key(self) -> str:
        return f"{self.name}-{self.state}"


class ClientMaster:
    """Reads the client registry; tolerant of a missing or empty file."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def exists(self) -> bool:
        return self.path.exists()

    def ensure_template(self) -> None:
        """Create an empty registry with headers if no file exists yet."""
        if self.path.exists():
            return
        try:
            wb = Workbook()
            sheet = wb.active
            sheet.title = SHEET_NAME
            sheet.append(HEADERS)
            for col, width in zip("ABCD", (35, 20, 22, 10)):
                sheet.column_dimensions[col].width = width
            wb.save(self.path)
            logger.info("Created client master template at %s", self.path)
        except Exception as e:
            logger.warning("Could not create client master template: %s", e)

    def records(self) -> List[ClientRecord]:
        # Always re-read: the register exists precisely to be edited between
        # runs, so a session-long cache would serve stale warnings.
        return self._load()

    def active_client_keys(self) -> Set[str]:
        return {r.key for r in self.records() if r.active}

    def all_client_keys(self) -> Set[str]:
        return {r.key for r in self.records()}

    def _load(self) -> List[ClientRecord]:
        if not self.path.exists():
            return []
        try:
            wb = load_workbook(self.path, data_only=True)
            sheet = wb[SHEET_NAME] if SHEET_NAME in wb.sheetnames else wb.active
            records = []
            for row in sheet.iter_rows(min_row=2, values_only=True):
                if not row or not row[0]:
                    continue
                name = str(row[0]).strip()
                state = str(row[1]).strip() if len(row) > 1 and row[1] else ""
                gstin = str(row[2]).strip() if len(row) > 2 and row[2] else ""
                # Excel may return bool False or int 0 here — only None/blank
                # means "not filled in" (active); an explicit no-value deactivates
                active_cell = row[3] if len(row) > 3 else None
                active_raw = "" if active_cell is None else str(active_cell).strip().lower()
                active = active_raw not in ("no", "n", "false", "0")
                if name and state:
                    records.append(ClientRecord(name, state, gstin, active))
            return records
        except Exception as e:
            logger.warning("Could not read client master %s: %s", self.path, e)
            return []
