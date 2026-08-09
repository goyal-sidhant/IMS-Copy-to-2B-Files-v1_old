# ui/tkinter_ui/main_window.py
"""Tkinter implementation of the GST automation tool UI."""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import datetime
import queue
import threading
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from ui.base_ui import BaseUI
from ui.tkinter_ui.widgets import create_labeled_frame, create_button
from ui.tkinter_ui.dialogs import ProcessingResultsDialog
from utils.constants import FINANCIAL_YEAR_MONTHS, YEARS_RANGE
from utils.logger import get_log_file

class TkinterApp(BaseUI):
    """Tkinter implementation of the GST automation tool."""

    def __init__(self):
        super().__init__()
        self.root = None
        self.variables = {}
        self.widgets = {}
        # Worker-thread to UI-thread hand-off: tkinter widgets must only be
        # touched from the main thread, so progress/completion events are
        # queued here and drained by _poll_worker_queue.
        self._worker_queue = queue.Queue()
        self._quit_requested = False

    def create_main_window(self) -> None:
        """Create and setup the main Tkinter window."""
        self.root = tk.Tk()
        self.root.title("Enhanced GST Processing Tool v4.0 - WITH COMPARATIVE ANALYSIS")
        self.root.geometry("700x600")
        self.root.resizable(True, True)
        
        # Create main container with scrollbar
        self._create_scrollable_container()
        
        # Create UI sections
        self._create_title_section()
        self._create_folder_selection_section()
        self._create_file_count_section()
        self._create_date_selection_section()
        self._create_comparison_section()
        self._create_progress_section()
        self._create_process_button()
        
        # Configure style
        self._configure_styles()
        
        # Load saved values
        self._load_saved_values()
        
        # Set up window closing handler
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        # Center window
        self._center_window()

        # Create the client register template on first launch
        self.processor.client_master.ensure_template()

        # Start draining worker-thread events
        self.root.after(100, self._poll_worker_queue)
    
    def _create_scrollable_container(self) -> None:
        """Create a scrollable container for the main content."""
        # Main container
        container = ttk.Frame(self.root)
        container.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(container, orient="vertical")
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Canvas
        canvas = tk.Canvas(container, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=canvas.yview)
        
        # Frame inside canvas
        self.main_frame = ttk.Frame(canvas)
        canvas_window = canvas.create_window((0, 0), window=self.main_frame, anchor="nw")
        
        # Configure canvas scrolling
        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        
        def on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        self.main_frame.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", on_canvas_configure)
        canvas.bind_all("<MouseWheel>", on_mousewheel)
        
        # Add padding
        self.content_frame = ttk.Frame(self.main_frame, padding=20)
        self.content_frame.pack(fill=tk.BOTH, expand=True)
    
    def _create_title_section(self) -> None:
        """Create title section."""
        title_label = ttk.Label(
            self.content_frame, 
            text="Enhanced GST Processing Tool v4.0", 
            font=("Arial", 16, "bold")
        )
        title_label.pack(pady=10)
        
        subtitle_label = ttk.Label(
            self.content_frame, 
            text="WITH COMPARATIVE ANALYSIS & BUSINESS INTELLIGENCE", 
            font=("Arial", 10, "italic")
        )
        subtitle_label.pack(pady=5)
    
    def _create_folder_selection_section(self) -> None:
        """Create folder selection section."""
        folder_frame = create_labeled_frame(
            self.content_frame, 
            "Input Folder (Auto-Detection Enabled)"
        )
        folder_frame.pack(fill=tk.X, pady=10)
        
        self.variables['input_folder'] = tk.StringVar()
        folder_entry = ttk.Entry(
            folder_frame, 
            textvariable=self.variables['input_folder'], 
            width=50
        )
        folder_entry.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        browse_btn = create_button(
            folder_frame,
            "Browse & Auto-Detect",
            self.on_folder_selected
        )
        browse_btn.pack(side=tk.RIGHT, padx=5)
        self.widgets['browse_btn'] = browse_btn
    
    def _create_file_count_section(self) -> None:
        """Create file count verification section."""
        count_frame = create_labeled_frame(
            self.content_frame,
            "File Count Verification"
        )
        count_frame.pack(fill=tk.X, pady=10)
        
        # Total clients
        ttk.Label(count_frame, text="Total Clients:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.variables['total_clients'] = tk.StringVar()
        self.widgets['total_clients_entry'] = ttk.Entry(count_frame, textvariable=self.variables['total_clients'], width=10)
        self.widgets['total_clients_entry'].grid(row=0, column=1, padx=5, pady=5, sticky="w")
        
        # Not generated
        ttk.Label(count_frame, text="Not Generated:").grid(row=0, column=2, padx=5, pady=5, sticky="w")
        self.variables['not_generated'] = tk.StringVar()
        self.widgets['not_generated_entry'] = ttk.Entry(count_frame, textvariable=self.variables['not_generated'], width=10)
        self.widgets['not_generated_entry'].grid(row=0, column=3, padx=5, pady=5, sticky="w")
        
        # Expected count
        ttk.Label(count_frame, text="Expected Count:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.variables['expected_count'] = tk.StringVar(value="0")
        expected_count_label = ttk.Label(count_frame, textvariable=self.variables['expected_count'])
        expected_count_label.grid(row=1, column=1, padx=5, pady=5, sticky="w")
        
        # Force reprocess toggle (incremental re-runs skip up-to-date outputs)
        self.variables['force_reprocess'] = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            count_frame,
            text="Force reprocess all (ignore up-to-date outputs from earlier runs)",
            variable=self.variables['force_reprocess']
        ).grid(row=2, column=0, columnspan=4, padx=5, pady=5, sticky="w")

        # Bind update function
        self.widgets['total_clients_entry'].bind("<KeyRelease>", self._update_expected_count)
        self.widgets['not_generated_entry'].bind("<KeyRelease>", self._update_expected_count)
    
    def _create_date_selection_section(self) -> None:
        """Create month and year selection section."""
        date_frame = create_labeled_frame(
            self.content_frame,
            "GSTR-2B Month/Year"
        )
        date_frame.pack(fill=tk.X, pady=10)
        
        # Month selection
        ttk.Label(date_frame, text="Month:").pack(side=tk.LEFT, padx=5)
        self.variables['month'] = tk.StringVar()
        self.widgets['month_combo'] = ttk.Combobox(
            date_frame, 
            textvariable=self.variables['month'],
            values=FINANCIAL_YEAR_MONTHS, 
            width=5, 
            state="readonly"
        )
        self.widgets['month_combo'].pack(side=tk.LEFT, padx=5)
        
        # Year selection
        ttk.Label(date_frame, text="Year:").pack(side=tk.LEFT, padx=20)
        self.variables['year'] = tk.StringVar()
        self.widgets['year_combo'] = ttk.Combobox(
            date_frame,
            textvariable=self.variables['year'],
            values=[str(year) for year in YEARS_RANGE],
            width=6,
            state="readonly"
        )
        self.widgets['year_combo'].pack(side=tk.LEFT, padx=5)

        # Scrolling the page must not silently change the selected month/year
        # (readonly comboboxes react to the mouse wheel by default)
        self.widgets['month_combo'].bind("<MouseWheel>", lambda e: "break")
        self.widgets['year_combo'].bind("<MouseWheel>", lambda e: "break")
    
    def _create_comparison_section(self) -> None:
        """Create comparative analysis section."""
        comparison_frame = create_labeled_frame(
            self.content_frame,
            "🔍 COMPARATIVE ANALYSIS (Up to 12 months)"
        )
        comparison_frame.pack(fill=tk.X, pady=10)
        
        # List management buttons
        button_row = ttk.Frame(comparison_frame)
        button_row.pack(pady=5)

        select_files_btn = create_button(
            button_row, "➕ Add Reports", self.select_comparison_files_handler
        )
        select_files_btn.pack(side=tk.LEFT, padx=5)
        self.widgets['select_files_btn'] = select_files_btn

        remove_btn = create_button(
            button_row, "➖ Remove Selected", self._remove_selected_comparison
        )
        remove_btn.pack(side=tk.LEFT, padx=5)
        self.widgets['remove_comp_btn'] = remove_btn

        clear_btn = create_button(
            button_row, "🗑 Clear All", self._clear_comparison
        )
        clear_btn.pack(side=tk.LEFT, padx=5)
        self.widgets['clear_comp_btn'] = clear_btn

        # Listbox for selected files
        ttk.Label(comparison_frame, text="Selected Reports:").pack(anchor=tk.W, pady=(10,0))
        self.widgets['comparison_listbox'] = tk.Listbox(comparison_frame, height=4)
        self.widgets['comparison_listbox'].pack(fill=tk.X, pady=5)

    def _remove_selected_comparison(self) -> None:
        """Remove the highlighted report from the comparison list."""
        selection = self.widgets['comparison_listbox'].curselection()
        if not selection:
            return
        self.remove_comparison_file(selection[0])
        self._update_comparison_list(self.comparison_files)

    def _clear_comparison(self) -> None:
        """Clear the whole comparison list."""
        self.clear_comparison_files()
        self._update_comparison_list(self.comparison_files)
    
    def _create_progress_section(self) -> None:
        """Create progress section."""
        progress_frame = create_labeled_frame(
            self.content_frame,
            "Progress"
        )
        progress_frame.pack(fill=tk.X, pady=10)
        
        label_row = ttk.Frame(progress_frame)
        label_row.pack(fill=tk.X, pady=5)
        self.widgets['progress_label'] = ttk.Label(label_row, text="Ready to process")
        self.widgets['progress_label'].pack(side=tk.LEFT, anchor=tk.W)
        ttk.Button(label_row, text="View Log", width=9,
                   command=self._view_log).pack(side=tk.RIGHT)
        
        self.widgets['progress_bar'] = ttk.Progressbar(
            progress_frame, 
            orient=tk.HORIZONTAL, 
            length=500, 
            mode="determinate"
        )
        self.widgets['progress_bar'].pack(fill=tk.X, pady=5)
    
    def _create_process_button(self) -> None:
        """Create the main process button."""
        button_frame = ttk.Frame(self.content_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        process_btn = ttk.Button(
            button_frame,
            text="🚀 Process Files & Generate Intelligence Report",
            command=self.process_files,
            style="Accent.TButton"
        )
        process_btn.pack(padx=5, pady=5, ipadx=10, ipady=5)
        self.widgets['process_btn'] = process_btn
    
    def _configure_styles(self) -> None:
        """Configure custom styles."""
        style = ttk.Style()
        style.configure("Accent.TButton", font=("Arial", 12, "bold"))
    
    def _load_saved_values(self) -> None:
        """Load saved configuration values."""
        # Set default values
        current_date = datetime.datetime.now()
        default_month = current_date.strftime("%b")
        default_year = str(current_date.year)
        
        values = {
            'input_folder': self.config.last_folder,
            'month': self.config.last_month or default_month,
            'year': self.config.last_year or default_year,
            'total_clients': self.config.total_clients,
            'not_generated': self.config.not_generated
        }
        self.set_input_values(values)
        
        # Load comparison files
        if self.config.last_comparison_files:
            self.comparison_files = self.config.last_comparison_files
            self._update_comparison_list(self.comparison_files)
    
    def _update_comparison_list(self, files: List[str]) -> None:
        """Update the comparison files listbox."""
        listbox = self.widgets['comparison_listbox']
        listbox.delete(0, tk.END)
        for file_path in files:
            filename = Path(file_path).name
            listbox.insert(tk.END, filename)
    
    def _update_expected_count(self, *args) -> None:
        """Update the expected count display."""
        try:
            total = int(self.variables['total_clients'].get()) if self.variables['total_clients'].get() else 0
            not_gen = int(self.variables['not_generated'].get()) if self.variables['not_generated'].get() else 0
            self.variables['expected_count'].set(str(total - not_gen))
        except ValueError:
            self.variables['expected_count'].set("Invalid")
    
    def _center_window(self) -> None:
        """Center the window on screen."""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
    
    def _on_closing(self) -> None:
        """Handle window closing."""
        if self._processing:
            if self._quit_requested:
                # User insists while cancellation is pending — warn that the
                # file currently being written may be left incomplete
                if self.ask_question(
                    "Force Quit",
                    "Still cancelling.\nForce quit now? The file currently "
                    "being written may be left incomplete."
                ):
                    self.root.destroy()
                return

            if not self.ask_question(
                "Quit", "Processing is still running.\nCancel processing and quit?"
            ):
                return

            # The dialog above is modal but tk keeps servicing events, so the
            # run may have finished while it was open — re-check before
            # committing to the cancel-then-quit path.
            if not self._processing:
                self.config.save()
                self.root.destroy()
                return

            if self._cancel_event is not None:
                self._cancel_event.set()
            self._quit_requested = True
            self.config.save()
            self.widgets['progress_label'].config(
                text="Cancelling — finishing current file..."
            )
            return

        if self.ask_question("Quit", "Do you want to quit?"):
            self.config.save()
            self.root.destroy()

    # Worker-thread plumbing
    def run_async(self, work: Callable, on_done: Callable) -> None:
        """Run `work` on a daemon thread; deliver the result via the UI queue."""
        def target():
            try:
                result, error = work(), None
            except Exception as e:
                result, error = None, e
            self._worker_queue.put(('done', result, error, on_done))

        threading.Thread(target=target, daemon=True).start()

    def _poll_worker_queue(self) -> None:
        """Drain worker events on the UI thread (progress + completion)."""
        try:
            while True:
                item = self._worker_queue.get_nowait()
                if item[0] == 'progress':
                    _, current, total, message = item
                    self.widgets['progress_bar']['maximum'] = max(total, 1)
                    self.widgets['progress_bar']['value'] = current
                    self.widgets['progress_label'].config(
                        text=f"Processing: {current}/{total} - {message}"
                    )
                elif item[0] == 'done':
                    _, result, error, on_done = item
                    if self._quit_requested:
                        self.root.destroy()
                        return
                    on_done(result, error)
        except queue.Empty:
            pass
        finally:
            # Always reschedule (unless the window is gone) so a failure in a
            # completion callback can't silently kill progress updates
            try:
                self.root.after(100, self._poll_worker_queue)
            except tk.TclError:
                pass  # window destroyed

    def _view_log(self) -> None:
        """Open the application log in the default text viewer."""
        log_file = get_log_file()
        if log_file.exists():
            try:
                import os
                os.startfile(log_file)
            except OSError:
                self.show_error("View Log", f"Could not open log file:\n{log_file}")
        else:
            self.show_info("View Log", "No log entries yet.")

    def show_results(self, result) -> None:
        """Show the per-client results table after a completed run."""
        dialog = ProcessingResultsDialog(self.root, result, get_log_file())
        dialog.show()

    def set_processing_state(self, processing: bool) -> None:
        """Disable the action buttons while processing so runs can't overlap."""
        state = tk.DISABLED if processing else tk.NORMAL
        for key in ('process_btn', 'browse_btn', 'select_files_btn',
                    'remove_comp_btn', 'clear_comp_btn'):
            widget = self.widgets.get(key)
            if widget is not None:
                widget.config(state=state)

        if processing:
            # Defensive: a stale pending-quit flag from an earlier aborted
            # close must never make this run exit the app on completion
            self._quit_requested = False
            self.widgets['progress_bar']['value'] = 0
            self.widgets['progress_label'].config(text="Starting processing...")
        else:
            self.widgets['progress_label'].config(text="Ready to process")

    # Implement abstract methods
    def show_progress(self, current: int, total: int, message: str) -> None:
        """Queue a progress update (safe to call from the worker thread)."""
        self._worker_queue.put(('progress', current, total, message))
    
    def show_error(self, title: str, message: str) -> None:
        """Show error dialog."""
        messagebox.showerror(title, message)
    
    def show_info(self, title: str, message: str) -> None:
        """Show information dialog."""
        messagebox.showinfo(title, message)
    
    def show_warning(self, title: str, message: str) -> None:
        """Show warning dialog."""
        messagebox.showwarning(title, message)
    
    def ask_question(self, title: str, message: str) -> bool:
        """Show yes/no question dialog."""
        return messagebox.askquestion(title, message) == "yes"
    
    def select_folder(self, title: str = "Select Folder") -> Optional[str]:
        """Show folder selection dialog."""
        return filedialog.askdirectory(title=title)
    
    def select_files(self, title: str = "Select Files", 
                    filetypes: List[Tuple[str, str]] = None) -> List[str]:
        """Show file selection dialog for multiple files."""
        if filetypes is None:
            filetypes = [("All files", "*.*")]
        
        files = filedialog.askopenfilenames(
            title=title,
            filetypes=filetypes,
            initialdir=self.variables['input_folder'].get() or self.config.last_folder
        )
        return list(files) if files else []
    
    def get_input_values(self) -> dict:
        """Get current input values from UI."""
        return {
            'input_folder': self.variables['input_folder'].get(),
            'month': self.variables['month'].get(),
            'year': self.variables['year'].get(),
            'total_clients': self.variables['total_clients'].get(),
            'not_generated': self.variables['not_generated'].get(),
            'force_reprocess': self.variables['force_reprocess'].get()
        }
    
    def set_input_values(self, values: dict) -> None:
        """Set input values in UI."""
        for key, value in values.items():
            if key in self.variables:
                self.variables[key].set(value)
        self._update_expected_count()
    
    def run(self) -> None:
        """Start the Tkinter event loop."""
        if self.root is None:
            self.create_main_window()
        self.root.mainloop()