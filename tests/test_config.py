# tests/test_config.py
"""Tests for ConfigManager path handling."""

from pathlib import Path

import config as config_module
from config import ConfigManager


def test_default_config_path_is_anchored_to_app_directory():
    """Config must not depend on the current working directory."""
    manager = ConfigManager()
    path = Path(manager.config_file)
    assert path.is_absolute()
    assert path.parent == Path(config_module.__file__).resolve().parent
