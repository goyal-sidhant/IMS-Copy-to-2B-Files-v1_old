# core/file_processor.py
"""Main file processing logic for GST automation tool."""

import json
import os
import shutil
import datetime
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Dict, Callable, Optional, Tuple, Any

from core.models import (
    ProcessingResult, ValidationResult, ClientInfo,
    SummaryData, ReportData, ComparisonData
)
from core.client_master import ClientMaster
from core.excel_handler import ExcelHandler
from core.validators import FileValidator
from core.analyzer import DataAnalyzer
from core.report_generator import ReportGenerator
from utils.file_utils import (
    check_file_month, extract_client_info, find_extra_files,
    get_best_file, create_output_folders, organize_files_by_client,
    get_unique_clients
)
from utils.constants import (
    StatusType, ErrorCode, CLIENT_MASTER_FILE, PROCESSING_WORKERS
)
from utils.logger import get_logger

logger = get_logger("processor")

APP_DIR = Path(__file__).resolve().parent.parent

class FileProcessor:
    """Main processor for GST files."""

    def __init__(self, client_master_path: Optional[Path] = None):
        self.excel_handler = ExcelHandler()
        self.validator = FileValidator()
        self.analyzer = DataAnalyzer()
        self.report_generator = ReportGenerator()
        self.client_master = ClientMaster(
            client_master_path or (APP_DIR / CLIENT_MASTER_FILE))
    
    def process_files(self, input_path: str, month: str, year: str,
                     total_clients: int = 0, not_generated: int = 0,
                     comparison_files: List[str] = None,
                     progress_callback: Callable = None,
                     cancel_event: Optional[threading.Event] = None,
                     force_reprocess: bool = False) -> ProcessingResult:
        """Main processing function."""
        try:
            input_path = Path(input_path)
            logger.info("Run started: %s %s, folder=%s, force=%s",
                        month, year, input_path, force_reprocess)

            # Validate input
            validation_result = self.validator.validate_files(
                input_path, month, year, total_clients, not_generated,
                client_master=self.client_master
            )

            if not validation_result.is_valid:
                return ProcessingResult(
                    success=False,
                    message=validation_result.error_message
                )

            # Setup
            month_year = f"{month} {year}"
            timestamp = datetime.datetime.now().strftime("%d%m%Y_%H%M%S")

            # Create (or reuse) the stable per-month output folder
            output_main_folder, processed_folder, created_folder = create_output_folders(
                input_path.parent, month_year
            )

            # Clear temp leftovers from any crashed earlier run
            for folder in (processed_folder, created_folder):
                for stray in folder.glob("*.tmp"):
                    try:
                        stray.unlink()
                    except OSError:
                        pass
            
            # Report file path
            report_path = output_main_folder / f"GSTR-2B Processing Report {month_year}_{timestamp}.xlsx"
            
            # Get all relevant files
            all_gstr2b_files = [f for f in input_path.glob("GSTR2B-*.xlsx") 
                               if check_file_month(f.stem, month, year)]
            all_ims_files = list(input_path.glob("ImsReco-*.xlsx"))
            
            # Find template for creating new GSTR-2B files
            template_file = self.excel_handler.find_template_gstr2b(input_path, month, year)
            
            # Find extra files
            extra_files = find_extra_files(input_path, month, year)
            
            # Organize files by client
            gstr_client_files = organize_files_by_client(all_gstr2b_files, "GSTR2B")
            ims_client_files = self._organize_ims_files(all_ims_files)
            
            # Get all unique clients
            all_clients = get_unique_clients(gstr_client_files, ims_client_files)
            
            # Process each client
            report_data = []
            summary_data = SummaryData(
                clients_with_gstr2b=len(gstr_client_files),
                clients_with_ims=len(ims_client_files),
                extra_files_count=len(extra_files)
            )
            
            sorted_clients = sorted(all_clients)
            total_operations = len(sorted_clients)
            results_by_index: Dict[int, ClientInfo] = {}
            completed = 0
            cancelled = False
            prior_state = self._load_state(output_main_folder)

            # Each client's work is independent file I/O — process in parallel
            with ThreadPoolExecutor(max_workers=PROCESSING_WORKERS) as executor:
                futures = {}
                for i, client_key in enumerate(sorted_clients):
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        break
                    futures[executor.submit(
                        self._process_single_client,
                        client_key, gstr_client_files, ims_client_files,
                        processed_folder, created_folder, month, year,
                        template_file, force_reprocess, prior_state
                    )] = (i, client_key)

                for future in as_completed(futures):
                    if future.cancelled():
                        continue  # dropped from the queue after a cancel
                    i, client_key = futures[future]
                    results_by_index[i] = future.result()
                    completed += 1
                    if progress_callback:
                        progress_callback(completed, total_operations,
                                          f"Completed: {client_key}")
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        # Let already-running clients finish; drop the queue
                        for pending in futures:
                            pending.cancel()

            # Record what was completed successfully, so the next run can
            # skip exactly those clients (and only those)
            new_state = dict(prior_state) if cancelled else {}
            for client_result in results_by_index.values():
                if (client_result.issue_type != StatusType.ERROR.value
                        and client_result.state_fingerprint is not None
                        and client_result.output_file is not None
                        and client_result.output_file.exists()):
                    key = f"{client_result.name}-{client_result.state}"
                    new_state[key] = {
                        'inputs': client_result.state_fingerprint,
                        'output': client_result.output_file.name,
                    }
            self._save_state(output_main_folder, new_state)

            if cancelled:
                logger.info("Run cancelled by user after %d/%d clients",
                            completed, total_operations)
                return ProcessingResult(
                    success=False,
                    message="Processing cancelled by user",
                    error_code="cancelled"
                )

            # Deterministic report order regardless of completion order
            for i in sorted(results_by_index):
                client_result = results_by_index[i]
                self._update_summary(summary_data, client_result)
                report_data.append(client_result)

            # Move outputs that no longer correspond to any current client or
            # chosen input file out of the deliverable folders
            self._reconcile_output_folders(
                (processed_folder, created_folder), report_data, prior_state)
            
            if cancel_event is not None and cancel_event.is_set():
                return ProcessingResult(
                    success=False,
                    message="Processing cancelled by user",
                    error_code="cancelled"
                )

            # Parse comparison files
            comparison_data, failed_comparison_files = self._parse_comparison_files(comparison_files)
            
            # Add current month data
            current_comparison = self._create_current_comparison_data(
                month, year, summary_data, report_data, report_path, extra_files
            )
            comparison_data.append(current_comparison)
            
            # Create report
            report_data_obj = ReportData(
                client_data=report_data,
                summary=summary_data,
                extra_files=extra_files,
                month_year=month_year,
                comparison_data=[self._comparison_to_dict(c) for c in comparison_data]
            )
            
            self.report_generator.create_detailed_report(report_path, report_data_obj)
            
            return ProcessingResult(
                success=True,
                message="Processing completed successfully",
                output_path=output_main_folder,
                details={
                    'summary': summary_data,
                    'report_path': report_path,
                    'comparison_periods': len(comparison_data),
                    'failed_comparison_files': failed_comparison_files,
                    'client_data': report_data
                }
            )
            
        except Exception as e:
            return ProcessingResult(
                success=False,
                message=f"Processing error: {str(e)}",
                error_code="general_error"
            )
    
    STATE_FILE = ".processing_state.json"
    SKIP_STATUS = "Skipped — output already up to date from a previous run"

    @staticmethod
    def _fingerprint(inputs: List[Path]) -> List[List]:
        """Identity of an input set: sorted (name, size, mtime_ns) triples.

        Comparing fingerprints (not output mtimes) means a changed, replaced,
        or newly arrived input always triggers reprocessing — even when file
        timestamps are preserved by OneDrive/zip/copy tools."""
        return [[p.name, p.stat().st_size, p.stat().st_mtime_ns]
                for p in sorted(inputs)]

    def _load_state(self, output_main_folder: Path) -> Dict[str, Any]:
        """Completion records of previous runs for this month."""
        state_path = output_main_folder / self.STATE_FILE
        try:
            if state_path.exists():
                state = json.loads(state_path.read_text(encoding="utf-8"))
                if isinstance(state, dict):
                    return state
                logger.warning("Ignoring non-dict state file %s", state_path)
        except Exception as e:
            logger.warning("Ignoring unreadable state file %s: %s", state_path, e)
        return {}

    def _save_state(self, output_main_folder: Path, state: Dict[str, Any]) -> None:
        state_path = output_main_folder / self.STATE_FILE
        tmp_path = state_path.with_name(state_path.name + ".tmp")
        try:
            tmp_path.write_text(json.dumps(state, indent=1), encoding="utf-8")
            os.replace(tmp_path, state_path)
        except Exception as e:
            logger.warning("Could not save processing state: %s", e)

    @staticmethod
    def _matches_state(client_key: str, fingerprint: List[List],
                       output_file: Path, prior_state: Dict[str, Any]) -> bool:
        entry = prior_state.get(client_key)
        return (entry is not None
                and entry.get('inputs') == fingerprint
                and entry.get('output') == output_file.name
                and output_file.exists())

    def _process_single_client(self, client_key: str,
                              gstr_client_files: Dict[str, List[Path]],
                              ims_client_files: Dict[str, Path],
                              processed_folder: Path, created_folder: Path,
                              month: str, year: str,
                              template_file: Optional[Path],
                              force_reprocess: bool = False,
                              prior_state: Optional[Dict[str, Any]] = None) -> ClientInfo:
        """Process a single client's files."""
        # State never contains '-', but client names can (e.g. "A-One Traders"),
        # so split from the right.
        client_name, state = client_key.rsplit("-", 1)
        has_gstr = client_key in gstr_client_files
        has_ims = client_key in ims_client_files
        prior_state = prior_state or {}

        client_info = ClientInfo(
            name=client_name,
            state=state,
            has_gstr2b=has_gstr,
            has_ims=has_ims
        )

        try:
            if has_gstr and has_ims:
                # Normal processing: merge IMS into GSTR2B
                gstr_file = get_best_file(gstr_client_files[client_key])
                ims_file = ims_client_files[client_key]
                output_file = processed_folder / gstr_file.name
                client_info.output_file = output_file
                fingerprint = self._fingerprint([gstr_file, ims_file])
                client_info.state_fingerprint = fingerprint

                if not force_reprocess and self._matches_state(
                        client_key, fingerprint, output_file, prior_state):
                    client_info.status = self.SKIP_STATUS
                    client_info.issue_type = StatusType.NONE.value
                    return client_info

                result = self.excel_handler.merge_ims_into_gstr2b(
                    gstr_file, ims_file, output_file
                )

                if result.success:
                    client_info.status = result.message
                    client_info.issue_type = StatusType.NONE.value
                else:
                    client_info.status = result.message
                    client_info.issue_type = StatusType.ERROR.value
                    client_info.error_code = result.error_code
                    logger.error("Merge failed for %s: %s", client_key, result.message)

            elif has_ims and not has_gstr:
                # Create GSTR2B from IMS
                ims_file = ims_client_files[client_key]
                output_file = created_folder / f"GSTR2B-{client_name}-{state}-{month} {year}.xlsx"
                client_info.output_file = output_file
                fingerprint = self._fingerprint([ims_file])
                client_info.state_fingerprint = fingerprint

                if not force_reprocess and self._matches_state(
                        client_key, fingerprint, output_file, prior_state):
                    client_info.status = self.SKIP_STATUS
                    client_info.issue_type = StatusType.CREATED.value
                    return client_info

                result = self.excel_handler.create_gstr2b_from_ims(
                    ims_file, created_folder, month, year, template_file
                )

                if result.success:
                    client_info.status = result.message
                    client_info.issue_type = StatusType.CREATED.value
                else:
                    client_info.status = result.message
                    client_info.issue_type = StatusType.ERROR.value
                    client_info.error_code = result.error_code
                    logger.error("Creation failed for %s: %s", client_key, result.message)

            elif has_gstr and not has_ims:
                # GSTR2B exists but no IMS
                gstr_file = get_best_file(gstr_client_files[client_key])
                output_file = processed_folder / gstr_file.name
                client_info.output_file = output_file
                client_info.issue_type = StatusType.WARNING.value
                client_info.error_code = ErrorCode.FILE_NOT_FOUND.value
                fingerprint = self._fingerprint([gstr_file])
                client_info.state_fingerprint = fingerprint

                if not force_reprocess and self._matches_state(
                        client_key, fingerprint, output_file, prior_state):
                    client_info.status = self.SKIP_STATUS
                    return client_info

                # Copy via temp-then-rename so an interrupted copy can't leave
                # a partial file at the deliverable path
                tmp_file = output_file.with_name(
                    f"{output_file.name}.{os.getpid()}-{threading.get_ident()}.tmp")
                try:
                    shutil.copy2(gstr_file, tmp_file)
                    os.replace(tmp_file, output_file)
                finally:
                    if tmp_file.exists():
                        try:
                            tmp_file.unlink()
                        except OSError:
                            pass
                client_info.status = "GSTR-2B processed without IMS (IMS Reco file not found)"

        except Exception as e:
            client_info.status = f"Processing Error: {str(e)}"
            client_info.issue_type = StatusType.ERROR.value
            client_info.error_code = ErrorCode.GENERAL_ERROR.value
            logger.exception("Unexpected error processing %s", client_key)

        return client_info
    
    @staticmethod
    def _reconcile_output_folders(folders: Tuple[Path, ...],
                                  report_clients: List[ClientInfo],
                                  prior_state: Dict[str, Any]) -> None:
        """Keep the deliverable folders in sync with the current report.

        Outputs from earlier runs whose client or chosen input has changed
        (superseded '(N)' downloads, renamed/removed clients) are moved into a
        'Superseded' subfolder instead of silently lingering as current.

        A client whose processing FAILED this run keeps every prior output —
        a failed rebuild must never remove the last good deliverable."""
        expected = {folder: set() for folder in folders}
        for client in report_clients:
            if client.output_file is not None:
                parent = Path(client.output_file).parent
                if parent in expected:
                    expected[parent].add(Path(client.output_file).name)
            if client.issue_type == StatusType.ERROR.value:
                # Protect the previous run's output (any folder) for this client
                prior_entry = prior_state.get(f"{client.name}-{client.state}")
                if prior_entry and prior_entry.get('output'):
                    for folder in expected:
                        expected[folder].add(prior_entry['output'])

        for folder, names in expected.items():
            if not folder.exists():
                continue
            for file in folder.glob("*.xlsx"):
                if file.name in names:
                    continue
                try:
                    superseded_folder = folder / "Superseded"
                    superseded_folder.mkdir(exist_ok=True)
                    destination = superseded_folder / file.name
                    generation = 1
                    while destination.exists():
                        generation += 1
                        destination = superseded_folder / (
                            f"{file.stem} (superseded {generation}){file.suffix}")
                    os.replace(file, destination)
                    logger.info("Moved superseded output to %s", destination)
                except OSError as e:
                    logger.warning("Could not move superseded file %s: %s",
                                   file, e)

    def _update_summary(self, summary: SummaryData, client: ClientInfo) -> None:
        """Update summary data based on client processing result."""
        if client.has_gstr2b and client.has_ims:
            summary.clients_with_both += 1
        elif client.has_gstr2b:
            summary.clients_gstr_only += 1
        elif client.has_ims:
            summary.clients_ims_only += 1
        
        if client.issue_type == StatusType.NONE.value:
            summary.files_processed += 1
        elif client.issue_type == StatusType.CREATED.value:
            summary.files_created += 1
        elif client.issue_type == StatusType.WARNING.value:
            # Warning files (GSTR-2B without IMS) are copied, hence processed —
            # counting them as errors too would push success+error rates past 100%.
            summary.files_processed += 1
        elif client.issue_type == StatusType.ERROR.value:
            summary.files_with_errors += 1
    
    def _organize_ims_files(self, all_ims_files: List[Path]) -> Dict[str, Path]:
        """Map client key to IMS file, resolving duplicates like GSTR-2B files
        (prefer the re-downloaded '(N)' copy over the original)."""
        ims_lists = organize_files_by_client(all_ims_files, "IMS")
        return {key: get_best_file(files) for key, files in ims_lists.items()}

    def _parse_comparison_files(self, comparison_files: List[str]) -> Tuple[List[ComparisonData], List[str]]:
        """Parse comparison files if provided.

        Returns the parsed data plus the names of files that could not be
        parsed, so the UI can tell the user instead of silently dropping them.
        """
        comparison_data = []
        failed_files = []

        if comparison_files:
            for file_path in comparison_files:
                data = self.analyzer.parse_historical_report(Path(file_path))
                if data:
                    comparison_data.append(data)
                else:
                    failed_files.append(Path(file_path).name)

        return comparison_data, failed_files
    
    def _create_current_comparison_data(self, month: str, year: str, 
                                       summary: SummaryData,
                                       client_data: List[ClientInfo],
                                       report_path: Path,
                                       extra_files: List[str]) -> ComparisonData:
        """Create comparison data for current processing."""
        return ComparisonData(
            month=month,
            year=year,
            period=f"{month} {year}",
            file_path=str(report_path),
            metrics=summary,
            clients=client_data,
            error_patterns=[c.issue_type for c in client_data 
                          if c.issue_type not in ['None', 'Created']]
        )
    
    def _comparison_to_dict(self, comparison: ComparisonData) -> Dict[str, Any]:
        """Convert ComparisonData to dictionary for report generation."""
        return {
            'month': comparison.month,
            'year': comparison.year,
            'period': comparison.period,
            'file_path': comparison.file_path,
            'clients_with_gstr2b': comparison.metrics.clients_with_gstr2b,
            'clients_with_ims': comparison.metrics.clients_with_ims,
            'clients_with_both': comparison.metrics.clients_with_both,
            'files_processed': comparison.metrics.files_processed,
            'files_created': comparison.metrics.files_created,
            'files_with_errors': comparison.metrics.files_with_errors,
            'extra_files': comparison.metrics.extra_files_count,
            'clients': [{'name': c.name, 'state': c.state, 'issue_type': c.issue_type} 
                       for c in comparison.clients],
            'error_patterns': comparison.error_patterns
        }
    
    def validate_and_preview(self, input_path: str, month: str, year: str,
                           total_clients: int = 0, not_generated: int = 0) -> ValidationResult:
        """Validate and preview files before processing."""
        return self.validator.validate_files(
            Path(input_path), month, year, total_clients, not_generated,
            client_master=self.client_master
        )
    
    def auto_detect_folder_info(self, folder_path: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """Auto-detect month, year, and client count from folder."""
        return self.validator.auto_detect_folder_info(folder_path)