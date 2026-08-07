# tests/test_ui_smoke.py
"""Smoke tests for the Tkinter UI wiring (window build, button disabling,
worker-queue progress). Skipped when no display is available."""

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def app():
    from ui.tkinter_ui.main_window import TkinterApp

    application = TkinterApp()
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
                'progress_bar', 'progress_label'):
        assert key in app.widgets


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
