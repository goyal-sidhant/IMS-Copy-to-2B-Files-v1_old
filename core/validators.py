# core/validators.py
"""Validation functions for GST automation tool."""

from pathlib import Path
from typing import Tuple, List, Dict, Optional
from collections import Counter

from core.models import ValidationResult
from utils.file_utils import check_file_month, extract_client_info, find_extra_files

class FileValidator:
    """Handles file validation operations."""

    def validate_files(self, input_path: Path, month: str, year: str,
                      total_clients: int = 0, not_generated: int = 0,
                      client_master=None) -> ValidationResult:
        """Validate files and return validation result."""
        if not input_path.exists():
            return ValidationResult(
                is_valid=False, 
                error_message="Input folder does not exist!"
            )
        
        if not month or not year:
            return ValidationResult(
                is_valid=False,
                error_message="Please select month and year!"
            )
        
        # Get files
        all_gstr2b_files = [f for f in input_path.glob("GSTR2B-*.xlsx") 
                           if check_file_month(f.stem, month, year)]
        all_ims_files = list(input_path.glob("ImsReco-*.xlsx"))
        extra_files = find_extra_files(input_path, month, year)
        
        # Organize by client
        gstr_clients = set()
        ims_clients = set()
        
        for f in all_gstr2b_files:
            client_name, state = extract_client_info(f.stem, "GSTR2B")
            if client_name and state:
                gstr_clients.add(f"{client_name}-{state}")
        
        for f in all_ims_files:
            client_name, state = extract_client_info(f.stem, "IMS")
            if client_name and state:
                ims_clients.add(f"{client_name}-{state}")
        
        # Check for potential issues
        issues = []
        warnings = []

        # An input folder with nothing to process is almost always a wrong
        # selection or archived inputs — refuse rather than produce an empty
        # run (which would supersede the month's existing deliverables)
        if not gstr_clients and not ims_clients:
            issues.append(
                f"No GSTR-2B or ImsReco files found for {month} {year} in this folder"
            )
        
        # Check file counts only when the user actually provided a total
        if total_clients > 0:
            expected_count = total_clients - not_generated

            if expected_count < 0:
                issues.append("Not Generated count cannot exceed Total Clients")
            elif len(gstr_clients) != expected_count:
                issues.append(f"Expected {expected_count} GSTR-2B files, found {len(gstr_clients)}")
        
        # Check for clients with only IMS files
        ims_only = ims_clients - gstr_clients
        if ims_only:
            warnings.append(f"{len(ims_only)} clients have only IMS Reco files (GSTR-2B will be created)")
        
        # Check for clients with only GSTR-2B files
        gstr_only = gstr_clients - ims_clients
        if gstr_only:
            warnings.append(f"{len(gstr_only)} clients have only GSTR-2B files (no IMS Reco)")
        
        # Check for extra files
        if extra_files:
            warnings.append(f"{len(extra_files)} extra files found that won't be processed")

        # Named checks against the client master, when one is maintained.
        # (IMS-only clients are NOT flagged as missing GSTR-2B — the tool
        # creates their GSTR-2B automatically.)
        if client_master is not None and client_master.exists():
            # One snapshot for both key sets — separate reads could tear if
            # the register is being saved in Excel at this moment
            register_records = client_master.records()
            registered = {r.key for r in register_records if r.active}
            all_registered = {r.key for r in register_records}
            if all_registered:
                found = gstr_clients | ims_clients
                missing = sorted(registered - found)
                if missing:
                    warnings.append(
                        "No files found for registered clients: " + ", ".join(missing))
                unknown = sorted(found - all_registered)
                if unknown:
                    warnings.append(
                        "Files found for clients not in the register: " + ", ".join(unknown))
                deactivated = sorted((found & all_registered) - registered)
                if deactivated:
                    warnings.append(
                        "Files found for deactivated clients: " + ", ".join(deactivated))
        
        file_counts = {
            'gstr2b_files': len(gstr_clients),
            'ims_files': len(ims_clients),
            'extra_files': len(extra_files),
            'ims_only': len(ims_only),
            'gstr_only': len(gstr_only)
        }
        
        return ValidationResult(
            is_valid=len(issues) == 0,
            error_message="\n".join(issues) if issues else "",
            warnings=warnings,
            file_counts=file_counts,
            issues=issues
        )
    
    def auto_detect_folder_info(self, folder_path: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """Auto-detect month, year, and client count from folder contents."""
        try:
            input_path = Path(folder_path)
            if not input_path.exists():
                return None, None, None
            
            # Find all GSTR2B files
            gstr2b_files = list(input_path.glob("GSTR2B-*.xlsx"))
            
            if not gstr2b_files:
                return None, None, 0
            
            # Extract months and years from files
            months_years = []
            for file in gstr2b_files:
                import re
                match = re.search(r'-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})', file.stem)
                if match:
                    months_years.append((match.group(1), match.group(2)))
            
            if not months_years:
                return None, None, 0
            
            # Get the most common month/year combination
            most_common = Counter(months_years).most_common(1)[0][0]
            detected_month, detected_year = most_common
            
            # Count unique clients for the detected month/year
            unique_clients = set()
            for file in gstr2b_files:
                if check_file_month(file.stem, detected_month, detected_year):
                    client_name, state = extract_client_info(file.stem, "GSTR2B")
                    if client_name and state:
                        unique_clients.add(f"{client_name}-{state}")
            
            client_count = len(unique_clients)
            
            return detected_month, detected_year, client_count
            
        except Exception as e:
            return None, None, None
    
    def get_error_details(self, error_type: str, context: str = "") -> Dict[str, any]:
        """Get detailed error message and suggested fixes."""
        error_details = {
            "file_not_found": {
                "description": "Required file is missing from the input folder",
                "suggestions": [
                    "Check if the file was accidentally moved or deleted",
                    "Verify the file naming convention matches the expected format",
                    "Ensure the month/year in filename is correct"
                ]
            },
            "filename_parse_error": {
                "description": "Cannot extract client information from filename",
                "suggestions": [
                    "Check filename follows format: GSTR2B-ClientName-State-MMM YYYY",
                    "Ensure there are no special characters in client name",
                    "Verify state code is correct (no spaces or special characters)"
                ]
            },
            "ims_sheet_missing": {
                "description": "IMS sheet not found in IMS Reco file",
                "suggestions": [
                    "Open the IMS Reco file manually and check sheet names",
                    "Rename the data sheet to 'IMS' if it exists with different name",
                    "Regenerate the IMS Reco file if it's corrupted"
                ]
            },
            "creation_error": {
                "description": "Failed to create new GSTR-2B file from IMS Reco",
                "suggestions": [
                    "Check if you have write permissions in the output folder",
                    "Ensure the IMS Reco file is not corrupted",
                    "Verify there's enough disk space available"
                ]
            },
            "file_locked": {
                "description": "File is currently open in another application",
                "suggestions": [
                    "Close Excel or any other application that might have the file open",
                    "Check if the file is being used by another process",
                    "Restart the application if the issue persists"
                ]
            }
        }
        
        if error_type in error_details:
            details = error_details[error_type]
            return {
                "description": details["description"],
                "suggestions": details["suggestions"],
                "formatted_message": f"{details['description']}\n\nSuggested fixes:\n" + 
                                   "\n".join(f"• {fix}" for fix in details['suggestions'])
            }
        else:
            return {
                "description": f"Unexpected error: {context}",
                "suggestions": [
                    "Check the error details above",
                    "Try processing individual files",
                    "Contact support if issue persists"
                ],
                "formatted_message": f"Unexpected error: {context}\n\nSuggested fixes:\n" +
                                   "• Check the error details above\n• Try processing individual files\n• Contact support if issue persists"
            }