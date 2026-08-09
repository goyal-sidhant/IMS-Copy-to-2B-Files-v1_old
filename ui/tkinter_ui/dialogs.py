# ui/tkinter_ui/dialogs.py
"""Custom dialogs for the Tkinter UI."""

import os
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from typing import Optional


class ProcessingResultsDialog:
    """Per-client results table shown after a completed run."""

    COLUMNS = ("client", "state", "gstr", "ims", "type", "status")
    HEADINGS = {
        "client": ("Client Name", 220),
        "state": ("State", 110),
        "gstr": ("GSTR-2B", 70),
        "ims": ("IMS", 60),
        "type": ("Result", 90),
        "status": ("Status", 340),
    }

    def __init__(self, parent, result, log_file: Optional[Path] = None):
        self.result = result
        self.log_file = log_file

        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Processing Results")
        self.dialog.geometry("920x560")
        self.dialog.transient(parent)
        self.dialog.grab_set()

        self._create_widgets()

    def _create_widgets(self):
        frame = ttk.Frame(self.dialog, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        # Summary line
        summary = self.result.details.get('summary')
        if summary is not None:
            summary_text = (
                f"Processed: {summary.files_processed}    "
                f"Created from IMS: {summary.files_created}    "
                f"Errors: {summary.files_with_errors}    "
                f"Extra files: {summary.extra_files_count}"
            )
            ttk.Label(frame, text=summary_text,
                      font=("Arial", 11, "bold")).pack(anchor=tk.W, pady=(0, 6))

        failed = self.result.details.get('failed_comparison_files') or []
        if failed:
            ttk.Label(
                frame,
                text="⚠️ Skipped unreadable comparison reports: " + ", ".join(failed),
                foreground="#b45309",
            ).pack(anchor=tk.W, pady=(0, 6))

        # Results table
        table_frame = ttk.Frame(frame)
        table_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree = ttk.Treeview(
            table_frame, columns=self.COLUMNS, show="headings",
            yscrollcommand=scrollbar.set
        )
        for key in self.COLUMNS:
            heading, width = self.HEADINGS[key]
            self.tree.heading(key, text=heading)
            self.tree.column(key, width=width, anchor=tk.W)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.tree.yview)

        self.tree.tag_configure("Error", background="#fecaca")
        self.tree.tag_configure("Warning", background="#fed7aa")
        self.tree.tag_configure("Created", background="#bfdbfe")

        self._paths_by_item = {}
        for client in self.result.details.get('client_data', []):
            item = self.tree.insert("", tk.END, values=(
                client.name,
                client.state,
                "Yes" if client.has_gstr2b else "No",
                "Yes" if client.has_ims else "No",
                client.issue_type,
                client.status,
            ), tags=(client.issue_type,))
            if client.output_file:
                self._paths_by_item[item] = client.output_file

        self.tree.bind("<Double-1>", self._on_double_click)
        ttk.Label(frame, text="Double-click a row to open that client's file.",
                  font=("Arial", 8, "italic")).pack(anchor=tk.W, pady=(4, 6))

        # Buttons
        button_frame = ttk.Frame(frame)
        button_frame.pack(pady=(4, 0))

        ttk.Button(button_frame, text="Open Output Folder",
                   command=self._open_output_folder).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Open Report",
                   command=self._open_report).pack(side=tk.LEFT, padx=5)
        if self.log_file is not None:
            ttk.Button(button_frame, text="View Log",
                       command=self._open_log).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Close",
                   command=self.dialog.destroy).pack(side=tk.LEFT, padx=5)

    @staticmethod
    def _open_path(path) -> None:
        try:
            if path and Path(path).exists():
                os.startfile(path)
        except OSError:
            pass

    def _on_double_click(self, event):
        item = self.tree.identify_row(event.y)
        if item and item in self._paths_by_item:
            self._open_path(self._paths_by_item[item])

    def _open_output_folder(self):
        self._open_path(self.result.output_path)

    def _open_report(self):
        self._open_path(self.result.details.get('report_path'))

    def _open_log(self):
        self._open_path(self.log_file)

    def show(self) -> None:
        self.dialog.wait_window()
