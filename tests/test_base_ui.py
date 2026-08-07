# tests/test_base_ui.py
"""Tests for BaseUI processing guard and completion reporting."""

from pathlib import Path

from ui.base_ui import BaseUI
from core.models import ProcessingResult, SummaryData


class FakeUI(BaseUI):
    """Minimal concrete UI for testing BaseUI behavior without tkinter."""

    def __init__(self):
        super().__init__()
        self.errors = []
        self.infos = []

    def create_main_window(self): pass
    def show_progress(self, current, total, message): pass
    def show_error(self, title, message): self.errors.append((title, message))
    def show_info(self, title, message): self.infos.append((title, message))
    def show_warning(self, title, message): pass
    def ask_question(self, title, message): return True
    def select_folder(self, title="Select Folder"): return ""
    def select_files(self, title="Select Files", filetypes=None): return []
    def run(self): pass
    def get_input_values(self):
        return {'input_folder': '', 'month': 'Jul', 'year': '2025',
                'total_clients': '', 'not_generated': ''}
    def set_input_values(self, values): pass


def test_process_files_ignored_while_already_processing():
    """A re-entrant call (double click) must be a no-op."""
    ui = FakeUI()
    calls = []
    ui.processor.process_files = lambda *a, **k: calls.append(1)
    ui._processing = True

    ui.process_files()

    assert calls == []
    assert ui.errors == []


def test_completion_message_lists_failed_comparison_files():
    ui = FakeUI()
    result = ProcessingResult(
        success=True,
        message="ok",
        output_path=Path("out"),
        details={
            'summary': SummaryData(),
            'report_path': Path("out/report.xlsx"),
            'comparison_periods': 2,
            'failed_comparison_files': ["Old Report Mar 2025.xlsx"],
        },
    )
    message = ui._format_completion_message(result, result.details['summary'])
    assert "Old Report Mar 2025.xlsx" in message
