# ui/tkinter_ui/dialogs.py
"""Custom dialogs for Tkinter UI."""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Dict, Any

class ProgressDialog:
    """A custom progress dialog window."""
    
    def __init__(self, parent, title: str = "Processing..."):
        self.parent = parent
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(title)
        self.dialog.geometry("400x150")
        self.dialog.resizable(False, False)
        
        # Make dialog modal
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Center dialog
        self._center_window()
        
        # Create widgets
        self._create_widgets()
        
        # Prevent closing
        self.dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        
    def _center_window(self):
        """Center the dialog on parent window."""
        self.dialog.update_idletasks()
        
        # Get parent position
        parent_x = self.parent.winfo_x()
        parent_y = self.parent.winfo_y()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()
        
        # Get dialog size
        dialog_width = self.dialog.winfo_width()
        dialog_height = self.dialog.winfo_height()
        
        # Calculate position
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        
        self.dialog.geometry(f"+{x}+{y}")
    
    def _create_widgets(self):
        """Create dialog widgets."""
        frame = ttk.Frame(self.dialog, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Message label
        self.message_label = ttk.Label(frame, text="Processing files...")
        self.message_label.pack(pady=(0, 10))
        
        # Progress bar
        self.progress_bar = ttk.Progressbar(
            frame, 
            length=350, 
            mode='determinate'
        )
        self.progress_bar.pack(pady=(0, 10))
        
        # Status label
        self.status_label = ttk.Label(frame, text="0 / 0")
        self.status_label.pack()
    
    def update(self, current: int, total: int, message: str = ""):
        """Update progress dialog."""
        if total > 0:
            self.progress_bar['maximum'] = total
            self.progress_bar['value'] = current
            self.status_label.config(text=f"{current} / {total}")
        
        if message:
            self.message_label.config(text=message)
        
        self.dialog.update()
    
    def close(self):
        """Close the dialog."""
        self.dialog.destroy()


class ValidationPreviewDialog:
    """Dialog to show file validation preview."""
    
    def __init__(self, parent, validation_result, month: str, year: str):
        self.parent = parent
        self.result = False
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("File Validation Preview")
        self.dialog.geometry("500x400")
        
        # Make dialog modal
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Create widgets
        self._create_widgets(validation_result, month, year)
        
        # Center dialog
        self._center_window()
    
    def _center_window(self):
        """Center the dialog on parent window."""
        self.dialog.update_idletasks()
        
        parent_x = self.parent.winfo_x()
        parent_y = self.parent.winfo_y()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()
        
        dialog_width = self.dialog.winfo_width()
        dialog_height = self.dialog.winfo_height()
        
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        
        self.dialog.geometry(f"+{x}+{y}")
    
    def _create_widgets(self, validation_result, month: str, year: str):
        """Create dialog widgets."""
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_label = ttk.Label(
            main_frame, 
            text=f"File Preview for {month} {year}",
            font=("Arial", 12, "bold")
        )
        title_label.pack(pady=(0, 10))
        
        # Text widget with scrollbar
        text_frame = ttk.Frame(main_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.text = tk.Text(
            text_frame, 
            wrap=tk.WORD, 
            yscrollcommand=scrollbar.set,
            height=15,
            width=60
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.text.yview)
        
        # Insert preview text
        preview_text = self._format_preview(validation_result)
        self.text.insert("1.0", preview_text)
        self.text.config(state=tk.DISABLED)
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        if validation_result.warnings:
            ttk.Button(
                button_frame,
                text="Continue",
                command=self._on_continue
            ).pack(side=tk.LEFT, padx=5)
            
            ttk.Button(
                button_frame,
                text="Cancel",
                command=self._on_cancel
            ).pack(side=tk.LEFT, padx=5)
        else:
            ttk.Button(
                button_frame,
                text="OK",
                command=self._on_continue
            ).pack()
    
    def _format_preview(self, validation_result) -> str:
        """Format validation result for display."""
        text = "File Counts:\n"
        text += "=" * 40 + "\n"
        
        counts = validation_result.file_counts
        text += f"• GSTR-2B files: {counts.get('gstr2b_files', 0)} clients\n"
        text += f"• IMS Reco files: {counts.get('ims_files', 0)} clients\n"
        text += f"• Extra files: {counts.get('extra_files', 0)}\n"
        text += f"• IMS only (GSTR-2B will be created): {counts.get('ims_only', 0)}\n"
        text += f"• GSTR-2B only (no IMS): {counts.get('gstr_only', 0)}\n\n"
        
        if validation_result.warnings:
            text += "⚠️ Warnings:\n"
            text += "=" * 40 + "\n"
            for warning in validation_result.warnings:
                text += f"• {warning}\n"
            text += "\n"
        
        if validation_result.issues:
            text += "❌ Issues:\n"
            text += "=" * 40 + "\n"
            for issue in validation_result.issues:
                text += f"• {issue}\n"
            text += "\n"
        
        if not validation_result.warnings and not validation_result.issues:
            text += "✅ All files look good!\n"
        else:
            text += "Do you want to continue with processing?"
        
        return text
    
    def _on_continue(self):
        """Handle continue button."""
        self.result = True
        self.dialog.destroy()
    
    def _on_cancel(self):
        """Handle cancel button."""
        self.result = False
        self.dialog.destroy()
    
    def show(self) -> bool:
        """Show dialog and return result."""
        self.dialog.wait_window()
        return self.result