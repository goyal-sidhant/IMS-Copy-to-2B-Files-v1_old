# core/file_processor.py
"""Main file processing logic for GST automation tool."""

import shutil
import datetime
import threading
from pathlib import Path
from typing import List, Dict, Callable, Optional, Tuple, Any

from core.models import (
    ProcessingResult, ValidationResult, ClientInfo, 
    SummaryData, ReportData, ComparisonData
)
from core.excel_handler import ExcelHandler
from core.validators import FileValidator
from core.analyzer import DataAnalyzer
from core.report_generator import ReportGenerator
from utils.file_utils import (
    check_file_month, extract_client_info, find_extra_files,
    get_best_file, create_output_folders, organize_files_by_client,
    get_unique_clients
)
from utils.constants import StatusType, ErrorCode

class FileProcessor:
    """Main processor for GST files."""
    
    def __init__(self):
        self.excel_handler = ExcelHandler()
        self.validator = FileValidator()
        self.analyzer = DataAnalyzer()
        self.report_generator = ReportGenerator()
    
    def process_files(self, input_path: str, month: str, year: str,
                     total_clients: int = 0, not_generated: int = 0,
                     comparison_files: List[str] = None,
                     progress_callback: Callable = None,
                     cancel_event: Optional[threading.Event] = None) -> ProcessingResult:
        """Main processing function."""
        try:
            input_path = Path(input_path)
            
            # Validate input
            validation_result = self.validator.validate_files(
                input_path, month, year, total_clients, not_generated
            )
            
            if not validation_result.is_valid:
                return ProcessingResult(
                    success=False,
                    message=validation_result.error_message
                )
            
            # Setup
            month_year = f"{month} {year}"
            timestamp = datetime.datetime.now().strftime("%d%m%Y_%H%M%S")
            
            # Create output folders
            output_main_folder, processed_folder, created_folder = create_output_folders(
                input_path.parent, month_year, timestamp
            )
            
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
            
            total_operations = len(all_clients)
            
            for i, client_key in enumerate(sorted(all_clients)):
                if cancel_event is not None and cancel_event.is_set():
                    return ProcessingResult(
                        success=False,
                        message="Processing cancelled by user",
                        error_code="cancelled"
                    )

                # Update progress
                if progress_callback:
                    progress_callback(i + 1, total_operations, f"Processing: {client_key}")
                
                # Process single client
                client_result = self._process_single_client(
                    client_key, gstr_client_files, ims_client_files,
                    processed_folder, created_folder, month, year, template_file
                )
                
                # Update summary
                self._update_summary(summary_data, client_result)
                
                # Add to report
                report_data.append(client_result)
            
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
                    'failed_comparison_files': failed_comparison_files
                }
            )
            
        except Exception as e:
            return ProcessingResult(
                success=False,
                message=f"Processing error: {str(e)}",
                error_code="general_error"
            )
    
    def _process_single_client(self, client_key: str, 
                              gstr_client_files: Dict[str, List[Path]],
                              ims_client_files: Dict[str, Path],
                              processed_folder: Path, created_folder: Path,
                              month: str, year: str, 
                              template_file: Optional[Path]) -> ClientInfo:
        """Process a single client's files."""
        # State never contains '-', but client names can (e.g. "A-One Traders"),
        # so split from the right.
        client_name, state = client_key.rsplit("-", 1)
        has_gstr = client_key in gstr_client_files
        has_ims = client_key in ims_client_files
        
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
                    
            elif has_ims and not has_gstr:
                # Create GSTR2B from IMS
                ims_file = ims_client_files[client_key]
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
                    
            elif has_gstr and not has_ims:
                # GSTR2B exists but no IMS
                gstr_file = get_best_file(gstr_client_files[client_key])
                shutil.copy2(gstr_file, processed_folder / gstr_file.name)
                client_info.status = "GSTR-2B processed without IMS (IMS Reco file not found)"
                client_info.issue_type = StatusType.WARNING.value
                client_info.error_code = ErrorCode.FILE_NOT_FOUND.value
                
        except Exception as e:
            client_info.status = f"Processing Error: {str(e)}"
            client_info.issue_type = StatusType.ERROR.value
            client_info.error_code = ErrorCode.GENERAL_ERROR.value
        
        return client_info
    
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
            Path(input_path), month, year, total_clients, not_generated
        )
    
    def auto_detect_folder_info(self, folder_path: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """Auto-detect month, year, and client count from folder."""
        return self.validator.auto_detect_folder_info(folder_path)