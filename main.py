# main.py
"""Entry point for the GST automation tool."""

import sys

from ui.ui_factory import UIFactory


def main():
    """Main entry point for the application."""
    try:
        app = UIFactory.create_ui("tkinter")
        app.create_main_window()
        app.run()

    except Exception as e:
        # print() is invisible when launched via pythonw/shortcut — show a
        # dialog so startup failures aren't silent
        error_message = f"Error starting application: {e}"
        try:
            import tkinter as tk
            from tkinter import messagebox
            hidden_root = tk.Tk()
            hidden_root.withdraw()
            messagebox.showerror("GST Processing Tool - Startup Error", error_message)
            hidden_root.destroy()
        except Exception:
            pass
        print(error_message)
        sys.exit(1)


if __name__ == "__main__":
    main()
