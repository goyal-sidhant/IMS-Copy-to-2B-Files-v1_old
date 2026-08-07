# tests/test_file_utils.py
"""Tests for file-utility helpers."""

from utils.file_utils import find_extra_files


def test_unparseable_ims_name_is_flagged_as_extra(tmp_path):
    """An ImsReco file whose name can't be parsed is skipped by processing,
    so it must show up as an extra file instead of vanishing silently."""
    (tmp_path / "ImsReco-Alpha-Delhi.xlsx").touch()  # no trailing period segment
    extra = find_extra_files(tmp_path, "Jul", "2025")
    assert "ImsReco-Alpha-Delhi.xlsx" in extra


def test_valid_ims_name_is_not_extra(tmp_path):
    (tmp_path / "ImsReco-Alpha-Delhi-Jul 2025.xlsx").touch()
    extra = find_extra_files(tmp_path, "Jul", "2025")
    assert extra == []


def test_unparseable_gstr2b_name_is_flagged_as_extra(tmp_path):
    """A GSTR2B file missing the state segment matches the month check but is
    dropped by processing — it must be surfaced as extra, same as IMS names."""
    (tmp_path / "GSTR2B-Acme-Jun 2026.xlsx").touch()
    extra = find_extra_files(tmp_path, "Jun", "2026")
    assert "GSTR2B-Acme-Jun 2026.xlsx" in extra


def test_valid_gstr2b_name_is_not_extra(tmp_path):
    (tmp_path / "GSTR2B-Acme-Delhi-Jun 2026.xlsx").touch()
    extra = find_extra_files(tmp_path, "Jun", "2026")
    assert extra == []
