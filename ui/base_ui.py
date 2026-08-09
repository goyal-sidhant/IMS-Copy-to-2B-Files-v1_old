# ui/base_ui.py
"""Abstract base class for UI implementations."""

import threading
from abc import ABC, abstractmethod
from typing import Optional, List, Tuple, Callable
from pathlib import Path

from core.file_processor import FileProcessor
from config import ConfigManager
from utils.constants import MAX_COMPARISON_FILES

class BaseUI(ABC):
    """Abstract base class for UI implementations."""

    def __init__(self):
        self.processor = FileProcessor()
        self.config = ConfigManager()
        self.comparison_files: List[str] = []
        self._processing = False
        self._cancel_event: Optional[threading.Event] = None
        
    @abstractmethod
    def create_main_window(self) -> None:
        """Create and setup the main window."""
        pass
    
    @abstractmethod
    def show_progress(self, current: int, total: int, message: str) -> None:
        """Update progress indication."""
        pass
    
    @abstractmethod
    def show_error(self, title: str, message: str) -> None:
        """Show error dialog."""
        pass
    
    @abstractmethod
    def show_info(self, title: str, message: str) -> None:
        """Show information dialog."""
        pass
    
    @abstractmethod
    def show_warning(self, title: str, message: str) -> None:
        """Show warning dialog."""
        pass
    
    @abstractmethod
    def ask_question(self, title: str, message: str) -> bool:
        """Show yes/no question dialog."""
        pass
    
    @abstractmethod
    def select_folder(self, title: str = "Select Folder") -> Optional[str]:
        """Show folder selection dialog."""
        pass
    
    @abstractmethod
    def select_files(self, title: str = "Select Files", 
                    filetypes: List[Tuple[str, str]] = None) -> List[str]:
        """Show file selection dialog for multiple files."""
        pass
    
    @abstractmethod
    def run(self) -> None:
        """Start the UI event loop."""
        pass
    
    @abstractmethod
    def get_input_values(self) -> dict:
        """Get current input values from UI."""
        pass
    
    @abstractmethod
    def set_input_values(self, values: dict) -> None:
        """Set input values in UI."""
        pass

    def run_async(self, work: Callable, on_done: Callable) -> None:
        """Run `work` and deliver (result, error) to `on_done`.

        Default implementation is synchronous; UI implementations override
        this to run `work` on a worker thread and deliver `on_done` on the
        UI thread, keeping the window responsive.
        """
        try:
            result = work()
        except Exception as e:
            on_done(None, e)
        else:
            on_done(result, None)

    def set_processing_state(self, processing: bool) -> None:
        """Enable/disable controls while processing. UI implementations override."""
        pass

    def validate_inputs(self) -> Tuple[bool, str]:
        """Validate user inputs before processing."""
        values = self.get_input_values()
        
        if not values.get('input_folder'):
            return False, "Please select an input folder"
        
        if not values.get('month') or not values.get('year'):
            return False, "Please select month and year"
        
        try:
            if values.get('total_clients'):
                int(values['total_clients'])
            if values.get('not_generated'):
                int(values['not_generated'])
        except ValueError:
            return False, "Client counts must be valid numbers"
        
        return True, ""
    
    def process_files(self) -> None:
        """Main processing function called from UI."""
        if self._processing:
            # Re-entrant call (e.g. double click on the Process button)
            return

        try:
            # Validate inputs
            is_valid, error_msg = self.validate_inputs()
            if not is_valid:
                self.show_error("Validation Error", error_msg)
                return

            # Get values
            values = self.get_input_values()

            # Validate and preview files
            validation_result = self.processor.validate_and_preview(
                values['input_folder'],
                values['month'],
                values['year'],
                int(values['total_clients']) if values['total_clients'] else 0,
                int(values['not_generated']) if values['not_generated'] else 0
            )

            if not validation_result.is_valid:
                self.show_error("Validation Error", validation_result.error_message)
                return

            # Show preview
            preview_text = self._format_preview(validation_result)

            if validation_result.warnings:
                if not self.ask_question("File Preview & Validation", preview_text):
                    return
            else:
                self.show_info("File Preview", preview_text)

            # Process files on a worker (UI implementations run this off the
            # UI thread so the window stays responsive)
            self._processing = True
            self._cancel_event = threading.Event()
            self.set_processing_state(True)

            cancel_event = self._cancel_event
            force_reprocess = bool(values.get('force_reprocess', False))

            def work():
                return self.processor.process_files(
                    values['input_folder'],
                    values['month'],
                    values['year'],
                    int(values['total_clients']) if values['total_clients'] else 0,
                    int(values['not_generated']) if values['not_generated'] else 0,
                    self.comparison_files,
                    self.show_progress,
                    cancel_event,
                    force_reprocess
                )

            self._saved_values = values
            self.run_async(work, self._on_processing_done)

        except Exception as e:
            self._processing = False
            self.set_processing_state(False)
            self.show_error("Unexpected Error", f"An unexpected error occurred:\n\n{str(e)}")

    def _on_processing_done(self, result, error) -> None:
        """Handle processing completion on the UI thread."""
        self._processing = False
        self._cancel_event = None
        self.set_processing_state(False)

        if error is not None:
            self.show_error("Unexpected Error", f"An unexpected error occurred:\n\n{str(error)}")
            return

        if result.success:
            values = getattr(self, '_saved_values', self.get_input_values())
            # Save configuration
            self.config.update({
                'last_folder': values['input_folder'],
                'last_month': values['month'],
                'last_year': values['year'],
                'total_clients': values['total_clients'],
                'not_generated': values['not_generated'],
                'last_comparison_files': self.comparison_files
            })
            self.config.save()

            # Show results (UI implementations may show a richer view)
            self.show_results(result)
        elif result.error_code == "cancelled":
            self.show_warning("Processing Cancelled", result.message)
        else:
            self.show_error("Processing Error", result.message)
    
    def show_results(self, result) -> None:
        """Present a completed run. Default: summary dialog + open folder."""
        summary = result.details.get('summary')
        message = self._format_completion_message(result, summary)
        self.show_info("Processing Complete", message)
        self._open_output_folder(result.output_path)

    def _format_preview(self, validation_result) -> str:
        """Format validation result for preview display."""
        values = self.get_input_values()
        text = f"File Preview for {values['month']} {values['year']}:\n\n"
        
        counts = validation_result.file_counts
        text += f"• GSTR-2B files: {counts.get('gstr2b_files', 0)} clients\n"
        text += f"• IMS Reco files: {counts.get('ims_files', 0)} clients\n"
        text += f"• Extra files: {counts.get('extra_files', 0)}\n\n"
        
        if validation_result.warnings:
            text += "⚠️ Potential Issues:\n"
            for warning in validation_result.warnings:
                text += f"  - {warning}\n"
            text += "\nDo you want to continue?"
        else:
            text += "✅ All files look good!"
        
        return text
    
    def _format_completion_message(self, result, summary) -> str:
        """Format completion message."""
        msg = "Processing Summary:\n"
        msg += f"• Clients with GSTR-2B: {summary.clients_with_gstr2b}\n"
        msg += f"• Clients with IMS Reco: {summary.clients_with_ims}\n"
        msg += f"• Files processed: {summary.files_processed}\n"
        msg += f"• GSTR-2B files created: {summary.files_created}\n"
        msg += f"• Files with errors: {summary.files_with_errors}\n"
        msg += f"• Extra files found: {summary.extra_files_count}\n"
        msg += f"• Comparison periods: {result.details.get('comparison_periods', 0)}\n\n"

        failed_comparisons = result.details.get('failed_comparison_files') or []
        if failed_comparisons:
            msg += "⚠️ These comparison reports could not be read and were skipped:\n"
            for name in failed_comparisons:
                msg += f"  - {name}\n"
            msg += "\n"

        msg += f"Output folder: {result.output_path}\n"
        msg += f"Report: {result.details.get('report_path', 'N/A')}"
        return msg
    
    def _open_output_folder(self, path: Path) -> None:
        """Open output folder in file explorer."""
        import os
        import platform
        
        if path and path.exists():
            if platform.system() == 'Windows':
                os.startfile(path)
            elif platform.system() == 'Darwin':  # macOS
                os.system(f'open "{path}"')
            else:  # Linux
                os.system(f'xdg-open "{path}"')
    
    def on_folder_selected(self) -> None:
        """Handle folder selection and auto-detection."""
        folder_path = self.select_folder("Select Input Folder")
        if folder_path:
            # Auto-detect information
            detected_month, detected_year, client_count = self.processor.auto_detect_folder_info(folder_path)
            
            # Update UI
            values = {
                'input_folder': folder_path,
                'month': detected_month or self.config.last_month,
                'year': detected_year or self.config.last_year,
                'total_clients': str(client_count) if client_count else self.config.total_clients,
                'not_generated': self.config.not_generated
            }
            self.set_input_values(values)
            
            if detected_month and detected_year:
                self.show_info(
                    "Auto-Detection Results",
                    f"Detected Information:\n"
                    f"• Month/Year: {detected_month} {detected_year}\n"
                    f"• Total Clients Found: {client_count}\n\n"
                    f"Please verify and adjust if needed."
                )
    
    def add_comparison_files(self, files: List[str]) -> None:
        """Append files to the comparison list (deduplicated, capped)."""
        merged = list(self.comparison_files)
        for file_path in files:
            if file_path not in merged:
                merged.append(file_path)
        if len(merged) > MAX_COMPARISON_FILES:
            self.show_warning(
                "Too Many Files",
                f"Maximum {MAX_COMPARISON_FILES} comparison files allowed. "
                f"Keeping the first {MAX_COMPARISON_FILES}."
            )
            merged = merged[:MAX_COMPARISON_FILES]
        self.comparison_files = merged
        self._remember_comparison_files()

    def remove_comparison_file(self, index: int) -> None:
        """Remove one file from the comparison list by position."""
        if 0 <= index < len(self.comparison_files):
            del self.comparison_files[index]
            self._remember_comparison_files()

    def clear_comparison_files(self) -> None:
        """Empty the comparison list."""
        self.comparison_files = []
        self._remember_comparison_files()

    def _remember_comparison_files(self) -> None:
        """Track the list in config; written to disk on quit/successful run."""
        self.config.last_comparison_files = self.comparison_files

    def _update_comparison_list(self, files: List[str]) -> None:
        """Refresh the comparison list display. UI implementations override."""
        pass

    def select_comparison_files_handler(self) -> None:
        """Handle adding comparison files via the file dialog."""
        files = self.select_files(
            "Select Previous GST Reports for Comparison",
            [("Excel files", "*.xlsx"), ("All files", "*.*")]
        )

        if files:
            self.add_comparison_files(files)
            self._update_comparison_list(self.comparison_files)