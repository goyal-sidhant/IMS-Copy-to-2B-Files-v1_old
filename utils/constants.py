# utils/constants.py
"""Constants used throughout the GST automation tool."""

from enum import Enum

# File naming patterns
GSTR2B_PATTERN = r'GSTR2B-(.+)-([^-]+)-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})'
IMS_PATTERN = r'ImsReco-(.+)-([^-]+)-'

# Month names
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FINANCIAL_YEAR_MONTHS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]

# Years range — extends automatically so the dropdown never runs out
import datetime as _datetime
YEARS_RANGE = range(2020, _datetime.date.today().year + 2)

# Excel column widths
DEFAULT_COLUMN_WIDTH = 15
WIDE_COLUMN_WIDTH = 30
EXTRA_WIDE_COLUMN_WIDTH = 50

# Configuration
CONFIG_FILE = "gst_tool_config.json"
CLIENT_MASTER_FILE = "clients.xlsx"
MAX_COMPARISON_FILES = 12
PROCESSING_WORKERS = 4

# Report sheet names
class SheetNames:
    SUMMARY = "Summary"
    DETAILED_REPORT = "Detailed Report"
    ERROR_DETAILS = "Error Details"
    EXTRA_FILES = "Extra Files"
    MONTHLY_TRENDS = "Monthly Trends"
    ERROR_ANALYTICS = "Error Analytics"
    EFFICIENCY_DASHBOARD = "Efficiency Dashboard"
    CLIENT_JOURNEY = "Client Journey Tracker"
    EXECUTIVE_DASHBOARD = "Executive Dashboard"
    ACTION_ITEMS = "Action Items & Recommendations"

# Colors for Excel
class ExcelColors:
    ERROR_RED = "FFFF0000"
    WARNING_ORANGE = "FFFFA500"
    CREATED_BLUE = "FF87CEEB"
    HEADER_BLUE = "FF4472C4"
    TAB_BLUE = "4472C4"
    TAB_GREEN = "70AD47"
    TAB_ORANGE = "FFA500"

# Status types
class StatusType(Enum):
    SUCCESS = "Success"
    ERROR = "Error"
    WARNING = "Warning"
    CREATED = "Created"
    NONE = "None"

# Error codes
class ErrorCode(Enum):
    FILE_NOT_FOUND = "file_not_found"
    FILENAME_PARSE_ERROR = "filename_parse_error"
    IMS_SHEET_MISSING = "ims_sheet_missing"
    CREATION_ERROR = "creation_error"
    FILE_LOCKED = "file_locked"
    GENERAL_ERROR = "general_error"