# tests/test_main.py
"""Tests for startup UI-preference handling."""

import main


def test_invalid_ui_preference_falls_back_to_tkinter():
    assert main.sanitize_ui_choice("pyqt6") == "tkinter"
    assert main.sanitize_ui_choice("garbage") == "tkinter"


def test_valid_ui_preference_kept():
    assert main.sanitize_ui_choice("tkinter") == "tkinter"
