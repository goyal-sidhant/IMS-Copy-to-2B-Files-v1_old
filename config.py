# config.py
"""Configuration management for GST automation tool."""

import json
import os
from typing import Dict, Any, List
from pathlib import Path
from utils.constants import CONFIG_FILE

class ConfigManager:
    """Manages application configuration."""

    def __init__(self, config_file: str = None):
        if config_file is None:
            # Anchor to the app folder so launching from a different working
            # directory doesn't lose settings or scatter stray config files.
            config_file = str(Path(__file__).resolve().parent / CONFIG_FILE)
        self.config_file = config_file
        self._config = self.load()
    
    def load(self) -> Dict[str, Any]:
        """Load configuration from file."""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading config: {e}")
        
        # Return default configuration
        return {
            "last_folder": "",
            "last_month": "",
            "last_year": "",
            "total_clients": "",
            "not_generated": "",
            "last_comparison_files": [],
            "ui_preference": "tkinter"
        }
    
    def save(self) -> bool:
        """Save current configuration to file."""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self._config, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set a configuration value."""
        self._config[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple configuration values."""
        self._config.update(updates)
    
    @property
    def last_folder(self) -> str:
        return self.get("last_folder", "")
    
    @last_folder.setter
    def last_folder(self, value: str) -> None:
        self.set("last_folder", value)
    
    @property
    def last_month(self) -> str:
        return self.get("last_month", "")
    
    @last_month.setter
    def last_month(self, value: str) -> None:
        self.set("last_month", value)
    
    @property
    def last_year(self) -> str:
        return self.get("last_year", "")
    
    @last_year.setter
    def last_year(self, value: str) -> None:
        self.set("last_year", value)
    
    @property
    def total_clients(self) -> str:
        return self.get("total_clients", "")
    
    @total_clients.setter
    def total_clients(self, value: str) -> None:
        self.set("total_clients", value)
    
    @property
    def not_generated(self) -> str:
        return self.get("not_generated", "")
    
    @not_generated.setter
    def not_generated(self, value: str) -> None:
        self.set("not_generated", value)
    
    @property
    def last_comparison_files(self) -> List[str]:
        return self.get("last_comparison_files", [])
    
    @last_comparison_files.setter
    def last_comparison_files(self, value: List[str]) -> None:
        self.set("last_comparison_files", value)
    
    @property
    def ui_preference(self) -> str:
        return self.get("ui_preference", "tkinter")
    
    @ui_preference.setter
    def ui_preference(self, value: str) -> None:
        self.set("ui_preference", value)