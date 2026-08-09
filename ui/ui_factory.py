# ui/ui_factory.py
"""Factory for creating UI instances."""

from ui.base_ui import BaseUI


class UIFactory:
    """Factory class for creating UI instances based on the selected type."""

    @staticmethod
    def create_ui(ui_type: str = "tkinter") -> BaseUI:
        """
        Create and return a UI instance based on the specified type.

        Args:
            ui_type: Type of UI to create (currently only 'tkinter')

        Returns:
            BaseUI: Instance of the requested UI type

        Raises:
            ValueError: If unknown UI type is specified
        """
        if ui_type.lower() == "tkinter":
            from ui.tkinter_ui.main_window import TkinterApp
            return TkinterApp()
        raise ValueError(f"Unknown UI type: {ui_type}")

    @staticmethod
    def get_available_ui_types() -> list:
        """Get list of available UI types."""
        return ["tkinter"]
