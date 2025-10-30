# utils/date_utils.py
"""Date and time utility functions."""

import datetime
from typing import Tuple, Optional

def get_current_month_year() -> Tuple[str, str]:
    """Get current month and year in the required format."""
    now = datetime.datetime.now()
    return now.strftime("%b"), str(now.year)

def format_timestamp() -> str:
    """Get formatted timestamp for file naming."""
    return datetime.datetime.now().strftime("%d%m%Y_%H%M%S")

def format_datetime() -> str:
    """Get formatted datetime for display."""
    return datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")

def parse_month_year(month_year_str: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse month and year from string format "MMM YYYY".
    
    Args:
        month_year_str: String in format "MMM YYYY" (e.g., "Jan 2024")
        
    Returns:
        Tuple of (month, year) or (None, None) if parsing fails
    """
    try:
        parts = month_year_str.strip().split()
        if len(parts) == 2:
            month = parts[0]
            year = parts[1]
            # Validate month
            valid_months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", 
                          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            if month in valid_months and len(year) == 4 and year.isdigit():
                return month, year
    except:
        pass
    return None, None

def get_financial_year(month: str, year: int) -> str:
    """
    Get financial year string based on month and year.
    
    Args:
        month: Three-letter month abbreviation
        year: Year as integer
        
    Returns:
        Financial year string (e.g., "2023-24")
    """
    # Financial year in India runs from April to March
    fy_start_months = ["Jan", "Feb", "Mar"]
    
    if month in fy_start_months:
        return f"{year-1}-{str(year)[2:]}"
    else:
        return f"{year}-{str(year+1)[2:]}"

def month_to_number(month: str) -> int:
    """Convert month abbreviation to number (1-12)."""
    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
        "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
        "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
    }
    return month_map.get(month, 0)