# tests/test_incremental.py
"""Tests for stable per-month output folders and incremental re-runs."""

import os

from openpyxl import Workbook

from core.file_processor import FileProcessor
from utils.file_utils import create_output_folders


def _make_client_files(folder, name="Alpha"):
    gstr = Workbook()
    gstr.active.title = "GSTR-2B"
    gstr.save(folder / f"GSTR2B-{name}-Delhi-Jul 2025.xlsx")
    ims = Workbook()
    ims.active.title = "IMS"
    ims.save(folder / f"ImsReco-{name}-Delhi-Jul 2025.xlsx")


def test_output_folder_is_stable_per_month(tmp_path):
    """Re-runs for the same month reuse one folder (no timestamp suffix)."""
    main1, processed1, created1 = create_output_folders(tmp_path, "Jul 2025")
    main2, processed2, created2 = create_output_folders(tmp_path, "Jul 2025")
    assert main1 == main2 == tmp_path / "GSTR-2B with IMS Jul 2025"
    assert processed1.exists() and created1.exists()


def test_second_run_skips_up_to_date_output(tmp_path):
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()

    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result1.success, result1.message
    merged = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    assert merged.exists()
    mtime_first = os.path.getmtime(merged)

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success, result2.message
    assert os.path.getmtime(merged) == mtime_first  # untouched: skipped
    assert result2.details['summary'].files_processed == 1  # still counted


def test_force_reprocess_rewrites_output(tmp_path):
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()

    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    merged = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    mtime_first = os.path.getmtime(merged)

    result2 = processor.process_files(str(tmp_path), "Jul", "2025",
                                      force_reprocess=True)
    assert result2.success
    assert os.path.getmtime(merged) >= mtime_first
    assert result2.details['summary'].files_processed == 1


def test_late_arriving_ims_with_old_mtime_is_merged(tmp_path):
    """Run 1: GSTR-2B only (copied). Run 2: an IMS file appears but carries an
    OLD mtime (OneDrive/zip/robocopy preserve timestamps). The client must be
    re-processed — the input SET changed, regardless of mtimes."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    gstr = Workbook()
    gstr.active.title = "GSTR-2B"
    gstr.save(tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx")

    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result1.success

    # IMS arrives, but with an mtime OLDER than everything else
    ims = Workbook()
    ims.active.title = "IMS"
    ims_path = tmp_path / "ImsReco-Alpha-Delhi-Jul 2025.xlsx"
    ims.save(ims_path)
    old = os.path.getmtime(tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx") - 9999
    os.utime(ims_path, (old, old))

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success

    from openpyxl import load_workbook
    merged = result2.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    assert "IMS" in load_workbook(merged).sheetnames


def test_unrecorded_output_is_reprocessed(tmp_path):
    """An output with no completion record (e.g. left by an interrupted run)
    must be rebuilt, not blessed as up to date."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    merged = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"

    # Simulate an interrupted earlier run: output present but no state record
    state_file = result1.output_path / ".processing_state.json"
    assert state_file.exists()
    state_file.unlink()
    merged.write_bytes(b"truncated garbage")  # corrupt, fresh mtime

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success
    from openpyxl import load_workbook
    assert "IMS" in load_workbook(merged).sheetnames  # rebuilt, opens fine


def test_no_temp_files_left_behind(tmp_path):
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    result = FileProcessor().process_files(str(tmp_path), "Jul", "2025")
    leftovers = list(result.output_path.rglob("*.tmp"))
    assert leftovers == []


def test_superseded_output_moved_aside(tmp_path):
    """When a re-downloaded '(1)' copy changes the chosen input, the previous
    output must not linger in Processed Files as if it were current."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    old_output = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    assert old_output.exists()

    # Re-downloaded copy appears; get_best_file will now prefer it
    gstr = Workbook()
    gstr.active.title = "GSTR-2B"
    gstr.save(tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025 (1).xlsx")

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success
    processed = result2.output_path / "Processed Files"
    assert (processed / "GSTR2B-Alpha-Delhi-Jul 2025 (1).xlsx").exists()
    assert not old_output.exists()  # moved out of the deliverable folder
    assert (processed / "Superseded" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx").exists()


def test_cancel_mid_run_returns_cancelled_code(tmp_path):
    """Cancelling with queued clients must honor the 'cancelled' contract,
    not surface a CancelledError as a generic processing error."""
    import threading
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    for i in range(12):
        gstr = Workbook()
        gstr.active.title = "GSTR-2B"
        gstr.save(tmp_path / f"GSTR2B-C{i:02d}-Delhi-Jul 2025.xlsx")

    cancel = threading.Event()

    def cancel_after_first(current, total, message):
        cancel.set()

    result = FileProcessor().process_files(
        str(tmp_path), "Jul", "2025",
        progress_callback=cancel_after_first, cancel_event=cancel,
    )
    assert not result.success
    assert result.error_code == "cancelled"


def test_empty_input_folder_refuses_to_run(tmp_path):
    """A folder with no GSTR-2B/IMS files must fail validation — never run,
    sweep deliverables to Superseded, or wipe the state file."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    merged = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    assert merged.exists()

    for f in tmp_path.glob("*.xlsx"):  # inputs archived away by mistake
        f.unlink()

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert not result2.success
    assert merged.exists()  # deliverables untouched
    assert not (result1.output_path / "Processed Files" / "Superseded").exists()


def test_failed_rerun_keeps_previous_good_output(tmp_path):
    """If a client's rebuild fails (corrupt re-download), the previous good
    deliverable must stay in Processed Files — not vanish into Superseded."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    good = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    assert good.exists()

    # A corrupt re-downloaded copy appears; get_best_file will prefer it
    (tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025 (1).xlsx").write_bytes(b"not a zip")

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success  # run completes; the client row shows the error
    assert result2.details['summary'].files_with_errors == 1
    assert good.exists()  # last good deliverable preserved


def test_non_dict_state_file_treated_as_empty(tmp_path):
    """A state file that parses as JSON but isn't a dict must be ignored,
    not turn every client into a processing error."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    (result1.output_path / ".processing_state.json").write_text("[1, 2]", encoding="utf-8")

    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success
    assert result2.details['summary'].files_with_errors == 0


def test_superseded_collision_preserves_both_copies(tmp_path):
    """Archiving a second generation of the same filename must not silently
    destroy the earlier archived copy."""
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    superseded = result1.output_path / "Processed Files" / "Superseded"
    superseded.mkdir()
    (superseded / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx").write_bytes(b"gen1")

    # New '(1)' input displaces the plain-name output into Superseded
    gstr = Workbook()
    gstr.active.title = "GSTR-2B"
    gstr.save(tmp_path / "GSTR2B-Alpha-Delhi-Jul 2025 (1).xlsx")
    result2 = processor.process_files(str(tmp_path), "Jul", "2025")
    assert result2.success

    archived = list(superseded.glob("GSTR2B-Alpha-Delhi-Jul 2025*.xlsx"))
    assert len(archived) == 2  # both generations kept


def test_stray_tmp_files_cleaned_at_run_start(tmp_path):
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()
    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    stray = result1.output_path / "Processed Files" / "GSTR2B-X.xlsx.123.tmp"
    stray.write_bytes(b"leftover from a crashed run")

    processor.process_files(str(tmp_path), "Jul", "2025")
    assert not stray.exists()


def test_changed_input_reprocesses_client(tmp_path):
    tmp_path = tmp_path / "inputs"
    tmp_path.mkdir()
    _make_client_files(tmp_path)
    processor = FileProcessor()

    result1 = processor.process_files(str(tmp_path), "Jul", "2025")
    merged = result1.output_path / "Processed Files" / "GSTR2B-Alpha-Delhi-Jul 2025.xlsx"
    mtime_first = os.path.getmtime(merged)

    # Touch the IMS input to make it newer than the output
    ims = tmp_path / "ImsReco-Alpha-Delhi-Jul 2025.xlsx"
    os.utime(ims, (os.path.getmtime(ims) + 10, os.path.getmtime(ims) + 10))

    processor.process_files(str(tmp_path), "Jul", "2025")
    assert os.path.getmtime(merged) > mtime_first
