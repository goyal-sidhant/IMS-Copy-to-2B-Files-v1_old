# utils/file_utils.py
"""File utility functions for GST automation tool."""

import re
from pathlib import Path
from typing import List, Tuple, Optional, Set, Dict
from utils.constants import GSTR2B_PATTERN, IMS_PATTERN

def check_file_month(filename: str, target_month: str, target_year: str) -> bool:
    """
    Check if a file contains the specified month and year at the end.
    Format: Any-prefix-MMM YYYY or Any-prefix-MMM YYYY (N)
    """
    match = re.search(r'-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})(\s*\(\d+\))?', filename)
    if match:
        month_in_file = match.group(1)
        year_in_file = match.group(2)
        return month_in_file == target_month and year_in_file == target_year
    return False

def extract_client_info(filename: str, file_type: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract client name and state from filename."""
    if file_type == "GSTR2B":
        pattern = GSTR2B_PATTERN
    else:  # IMS
        pattern = IMS_PATTERN
    
    match = re.search(pattern, filename)
    if match:
        client_name = match.group(1)
        # Remove any (N) suffix from client name
        client_name = re.sub(r'\s*\(\d+\)\s*$', '', client_name)
        state = match.group(2)
        return client_name, state
    return None, None

def extract_month_year_from_report(report_file: Path) -> Tuple[Optional[str], Optional[str]]:
    """Extract month and year from report filename."""
    try:
        match = re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})', report_file.stem)
        if match:
            return match.group(1), match.group(2)
    except:
        pass
    return None, None

def find_extra_files(input_path: Path, month: str, year: str) -> List[str]:
    """Find files that don't match expected GSTR2B or ImsReco patterns."""
    extra_files = []
    all_files = list(input_path.glob("*.xlsx"))
    
    for file in all_files:
        filename = file.stem
        
        # Check if it's a valid GSTR2B file — same parse guard as IMS below:
        # a name processing can't parse must be surfaced, not silently dropped
        is_gstr2b = (filename.startswith("GSTR2B-")
                     and check_file_month(filename, month, year)
                     and extract_client_info(filename, "GSTR2B") != (None, None))

        # Check if it's a valid ImsReco file — a name that doesn't parse would
        # be silently skipped by processing, so surface it as an extra file.
        is_ims = (filename.startswith("ImsReco-")
                  and extract_client_info(filename, "IMS") != (None, None))
        
        # If it's neither, it's an extra file
        if not is_gstr2b and not is_ims:
            extra_files.append(file.name)
    
    return extra_files

def get_best_file(files: List[Path]) -> Optional[Path]:
    """From a list of similar files, prioritize files with (1) if available."""
    if not files:
        return None
    
    # Look for files with " (1)" in the name
    duplicate_files = [f for f in files if re.search(r'\(\d+\)', f.stem)]
    
    if duplicate_files:
        # Return the first duplicate (usually with " (1)" suffix)
        return duplicate_files[0]
    
    # If no duplicates with numbers in brackets, return the original file
    return files[0]

def create_output_folders(parent_dir: Path, month_year: str) -> Tuple[Path, Path, Path]:
    """Create (or reuse) the stable per-month output folder structure.

    One folder per month — re-runs write into the same place, which is what
    makes incremental skipping possible. Reports inside carry timestamps.
    """
    output_main_folder = parent_dir / f"GSTR-2B with IMS {month_year}"
    output_main_folder.mkdir(exist_ok=True)
    
    # Create subfolders
    processed_folder = output_main_folder / "Processed Files"
    processed_folder.mkdir(exist_ok=True)
    
    created_folder = output_main_folder / "Created GSTR-2B Files"
    created_folder.mkdir(exist_ok=True)
    
    return output_main_folder, processed_folder, created_folder

def organize_files_by_client(files: List[Path], file_type: str) -> Dict[str, List[Path]]:
    """Organize files by client key (name-state)."""
    from collections import defaultdict
    client_files = defaultdict(list)
    
    for f in files:
        client_name, state = extract_client_info(f.stem, file_type)
        if client_name and state:
            key = f"{client_name}-{state}"
            client_files[key].append(f)
    
    return dict(client_files)

def get_unique_clients(gstr_files: Dict[str, List[Path]], ims_files: Dict[str, Path]) -> Set[str]:
    """Get all unique client keys."""
    return set(gstr_files.keys()) | set(ims_files.keys())