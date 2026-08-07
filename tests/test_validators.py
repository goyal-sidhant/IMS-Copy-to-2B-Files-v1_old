# tests/test_validators.py
"""Tests for FileValidator.validate_files count handling."""

from pathlib import Path

from core.validators import FileValidator


def _make_files(folder: Path, names: list[str]) -> None:
    for name in names:
        (folder / name).touch()


def test_blank_total_clients_does_not_block(tmp_path):
    """Leaving Total Clients empty (passed as 0) must not fail validation."""
    _make_files(tmp_path, ["GSTR2B-Alpha-Delhi-Jul 2025.xlsx"])
    result = FileValidator().validate_files(tmp_path, "Jul", "2025", 0, 0)
    assert result.is_valid, result.error_message


def test_provided_count_mismatch_blocks(tmp_path):
    """An explicitly provided count that doesn't match must fail validation."""
    _make_files(tmp_path, ["GSTR2B-Alpha-Delhi-Jul 2025.xlsx"])
    result = FileValidator().validate_files(tmp_path, "Jul", "2025", 5, 0)
    assert not result.is_valid


def test_provided_count_match_passes(tmp_path):
    _make_files(tmp_path, [
        "GSTR2B-Alpha-Delhi-Jul 2025.xlsx",
        "GSTR2B-Beta-Haryana-Jul 2025.xlsx",
    ])
    result = FileValidator().validate_files(tmp_path, "Jul", "2025", 2, 0)
    assert result.is_valid, result.error_message


def test_not_generated_exceeding_total_blocks(tmp_path):
    _make_files(tmp_path, ["GSTR2B-Alpha-Delhi-Jul 2025.xlsx"])
    result = FileValidator().validate_files(tmp_path, "Jul", "2025", 1, 3)
    assert not result.is_valid
