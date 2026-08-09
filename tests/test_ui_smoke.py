# tests/test_ui_smoke.py
"""Smoke tests for the Tkinter UI wiring (window build, button disabling,
worker-queue progress). Skipped when no display is available."""

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def app(tmp_path):
    from core.client_master import ClientMaster
    from ui.tkinter_ui.main_window import TkinterApp

    application = TkinterApp()
    # Keep the client-master template out of the real app folder during tests
    application.processor.client_master = ClientMaster(tmp_path / "clients.xlsx")
    try:
        application.create_main_window()
    except tk.TclError as e:
        pytest.skip(f"No display available for tkinter ({e})")
    application.root.withdraw()
    yield application
    try:
        application.root.destroy()
    except tk.TclError:
        pass


def test_main_window_builds(app):
    assert app.root is not None
    for key in ('process_btn', 'browse_btn', 'select_files_btn',
                'remove_comp_btn', 'clear_comp_btn',
                'progress_bar', 'progress_label'):
        assert key in app.widgets
    assert 'force_reprocess' in app.variables
    assert app.get_input_values()['force_reprocess'] is False


def test_results_dialog_builds_with_client_rows(app):
    from pathlib import Path
    from core.models import ProcessingResult, SummaryData, ClientInfo
    from ui.tkinter_ui.dialogs import ProcessingResultsDialog

    result = ProcessingResult(
        success=True, message="ok", output_path=Path("out"),
        details={
            'summary': SummaryData(files_processed=1, files_with_errors=1),
            'report_path': Path("out/report.xlsx"),
            'client_data': [
                ClientInfo(name="Alpha", state="Delhi", has_gstr2b=True,
                           has_ims=True, status="merged", issue_type="None",
                           output_file=Path("out/a.xlsx")),
                ClientInfo(name="Beta", state="Delhi", has_gstr2b=True,
                           has_ims=False, status="failed", issue_type="Error"),
            ],
            'failed_comparison_files': ["old.xlsx"],
        },
    )
    dialog = ProcessingResultsDialog(app.root, result)
    rows = dialog.tree.get_children()
    assert len(rows) == 2
    assert dialog.tree.item(rows[0])['values'][0] == "Alpha"
    dialog.dialog.destroy()


def test_processing_state_disables_buttons(app):
    app.set_processing_state(True)
    assert str(app.widgets['process_btn']['state']) == 'disabled'
    assert str(app.widgets['browse_btn']['state']) == 'disabled'
    assert str(app.widgets['select_files_btn']['state']) == 'disabled'

    app.set_processing_state(False)
    assert str(app.widgets['process_btn']['state']) == 'normal'


def test_progress_events_flow_through_queue(app):
    app.show_progress(3, 10, "Processing: Alpha-Delhi")
    app._poll_worker_queue()
    assert app.widgets['progress_bar']['value'] == 3
    assert app.widgets['progress_bar']['maximum'] == 10
    assert "3/10" in app.widgets['progress_label']['text']


def _window_alive(root):
    try:
        return bool(root.winfo_exists())
    except tk.TclError:
        return False


def test_quit_confirm_race_still_quits(app):
    """If the worker finishes while the quit-confirm dialog is open, answering
    Yes must still quit — and must not poison _quit_requested for later runs."""
    app._processing = True

    def fake_ask(title, message):
        # Simulate the run completing while the modal dialog is open
        app._processing = False
        app._cancel_event = None
        return True

    app.ask_question = fake_ask
    app._on_closing()

    assert not app._quit_requested
    assert not _window_alive(app.root)


def test_force_quit_warns_about_partial_file(app):
    """The force-quit path (second close during cancellation) must ask for
    confirmation, since it can leave a partially written output file."""
    app._processing = True
    app._quit_requested = True
    asked = []

    def fake_ask(title, message):
        asked.append(message)
        return True

    app.ask_question = fake_ask
    app._on_closing()

    assert asked, "force quit must confirm before destroying the window"
    assert not _window_alive(app.root)


def test_run_async_delivers_result_via_queue(app):
    delivered = []
    app.run_async(lambda: 42, lambda result, error: delivered.append((result, error)))

    import time
    deadline = time.time() + 5
    while not delivered and time.time() < deadline:
        app._poll_worker_queue()
        time.sleep(0.01)

    assert delivered == [(42, None)]
