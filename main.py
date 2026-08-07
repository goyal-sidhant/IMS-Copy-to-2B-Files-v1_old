# main.py
"""Entry point for the GST automation tool."""

import sys
import argparse
from config import ConfigManager
from ui.ui_factory import UIFactory

def select_ui_type() -> str:
    """
    Select UI type based on command line arguments or saved preference.
    
    Returns:
        str: Selected UI type ('tkinter' or 'pyqt6')
    """
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="GST Processing Tool with Comparative Analysis")
    parser.add_argument(
        '--ui', 
        choices=['tkinter', 'pyqt6'], 
        help='UI framework to use'
    )
    parser.add_argument(
        '--select-ui',
        action='store_true',
        help='Show UI selection dialog'
    )
    
    args = parser.parse_args()
    
    # If UI type specified in command line, use it
    if args.ui:
        return args.ui
    
    # Load saved preference
    config = ConfigManager()
    
    # If select-ui flag is set, show selection dialog
    if args.select_ui:
        return show_ui_selection_dialog(config)

    # Return saved preference or default — an invalid/unimplemented saved
    # preference (e.g. hand-edited config) must not brick every launch
    preference = config.ui_preference
    if preference not in UIFactory.get_available_ui_types():
        return "tkinter"
    return preference

def show_ui_selection_dialog(config: ConfigManager) -> str:
    """
    Show a simple dialog to select UI type.
    
    Args:
        config: ConfigManager instance
        
    Returns:
        str: Selected UI type
    """
    import tkinter as tk
    from tkinter import ttk
    
    # Create selection window
    root = tk.Tk()
    root.title("Select UI Type")
    root.geometry("400x200")
    
    # Center window
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f"{width}x{height}+{x}+{y}")
    
    # Result variable
    result = tk.StringVar(value=config.ui_preference)
    
    # Create UI elements
    frame = ttk.Frame(root, padding=20)
    frame.pack(fill=tk.BOTH, expand=True)
    
    ttk.Label(
        frame, 
        text="Select the UI framework to use:",
        font=("Arial", 12)
    ).pack(pady=(0, 20))
    
    # Radio buttons
    ttk.Radiobutton(
        frame,
        text="Tkinter (Classic UI - Recommended)",
        variable=result,
        value="tkinter"
    ).pack(anchor=tk.W, pady=5)
    
    ttk.Radiobutton(
        frame,
        text="PyQt6 (Modern UI - Coming Soon)",
        variable=result,
        value="pyqt6",
        state="disabled"  # Disable until implemented
    ).pack(anchor=tk.W, pady=5)
    
    # Save preference checkbox
    save_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(
        frame,
        text="Save as default preference",
        variable=save_var
    ).pack(anchor=tk.W, pady=(20, 10))
    
    def on_ok():
        if save_var.get():
            config.ui_preference = result.get()
            config.save()
        root.destroy()
    
    # OK button
    ttk.Button(
        frame,
        text="OK",
        command=on_ok
    ).pack(pady=10)
    
    # Run dialog
    root.mainloop()
    
    return result.get()

def main():
    """Main entry point for the application."""
    try:
        # Select UI type
        ui_type = select_ui_type()
        
        # Create UI using factory
        app = UIFactory.create_ui(ui_type)
        
        # Create main window
        app.create_main_window()
        
        # Run the application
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