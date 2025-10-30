# ui/ui_factory.py
"""Factory pattern for creating UI instances."""

from typing import Optional
from ui.base_ui import BaseUI

class UIFactory:
    """Factory class for creating UI instances based on the selected type."""
    
    @staticmethod
    def create_ui(ui_type: str = "tkinter") -> BaseUI:
        """
        Create and return a UI instance based on the specified type.
        
        Args:
            ui_type: Type of UI to create ('tkinter' or 'pyqt6')
            
        Returns:
            BaseUI: Instance of the requested UI type
            
        Raises:
            ValueError: If unknown UI type is specified
        """
        ui_type = ui_type.lower()
        
        if ui_type == "tkinter":
            from ui.tkinter_ui.main_window import TkinterApp
            return TkinterApp()
        elif ui_type == "pyqt6":
            # PyQt6 implementation would go here
            # from ui.pyqt6_ui.main_window import PyQt6App
            # return PyQt6App()
            raise NotImplementedError("PyQt6 UI is not implemented yet")
        else:
            raise ValueError(f"Unknown UI type: {ui_type}")
    
    @staticmethod
    def get_available_ui_types() -> list:
        """Get list of available UI types."""
        return ["tkinter"]  # Add "pyqt6" when implemented