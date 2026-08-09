# core/models.py
"""Data models for the GST automation tool."""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

@dataclass
class ClientInfo:
    """Information about a client."""
    name: str
    state: str
    has_gstr2b: bool = False
    has_ims: bool = False
    status: str = ""
    issue_type: str = "None"
    error_code: str = ""
    output_file: Optional[Path] = None
    # Input-set identity used by incremental re-runs (internal, not reported)
    state_fingerprint: Optional[List[List]] = None
    
    @property
    def client_key(self) -> str:
        """Get unique client identifier."""
        return f"{self.name}-{self.state}"

@dataclass
class ProcessingResult:
    """Result of file processing operation."""
    success: bool
    message: str
    error_code: Optional[str] = None
    output_path: Optional[Path] = None
    details: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ValidationResult:
    """Result of file validation."""
    is_valid: bool
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)
    file_counts: Dict[str, int] = field(default_factory=dict)
    issues: List[str] = field(default_factory=list)

@dataclass
class SummaryData:
    """Summary statistics for processing."""
    clients_with_gstr2b: int = 0
    clients_with_ims: int = 0
    clients_with_both: int = 0
    clients_gstr_only: int = 0
    clients_ims_only: int = 0
    files_processed: int = 0
    files_created: int = 0
    files_with_errors: int = 0
    extra_files_count: int = 0

@dataclass
class ReportData:
    """Data for generating reports."""
    client_data: List[ClientInfo]
    summary: SummaryData
    extra_files: List[str]
    month_year: str
    comparison_data: List[Dict[str, Any]] = field(default_factory=list)
    processing_timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class ComparisonData:
    """Historical data for comparison."""
    month: str
    year: str
    period: str
    file_path: str
    metrics: SummaryData
    clients: List[ClientInfo] = field(default_factory=list)
    error_patterns: List[str] = field(default_factory=list)

@dataclass
class ChartConfig:
    """Configuration for creating charts."""
    chart_type: str  # 'line', 'bar', 'pie'
    title: str
    x_label: str = ""
    y_label: str = ""
    position: str = "A1"
    data_range: Optional[Any] = None

@dataclass
class ErrorDetail:
    """Detailed error information."""
    error_type: str
    description: str
    suggestions: List[str]
    context: str = ""

@dataclass
class EfficiencyMetrics:
    """Efficiency metrics for dashboard."""
    period: str
    total_clients: int
    success_rate: float
    error_rate: float
    successfully_completed: int