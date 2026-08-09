# core/analyzer.py
"""Data analysis operations for GST automation tool."""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict, Counter
from openpyxl import load_workbook

from core.models import ClientInfo, ComparisonData, EfficiencyMetrics, SummaryData
from utils.file_utils import extract_month_year_from_report
from utils.date_utils import month_to_number
from utils.logger import get_logger

logger = get_logger("analyzer")

class DataAnalyzer:
    """Handles data analysis and comparison operations."""
    
    def parse_historical_report(self, file_path: Path) -> Optional[ComparisonData]:
        """Parse a historical report: prefer the run.json sidecar (exact
        numbers written at generation time), fall back to Excel parsing."""
        manifest_data = self._parse_manifest(Path(file_path))
        if manifest_data is not None:
            return manifest_data
        return self._parse_report_excel(Path(file_path))

    def _parse_manifest(self, file_path: Path) -> Optional[ComparisonData]:
        """Build ComparisonData from the report's JSON sidecar, if usable."""
        manifest_path = file_path.with_suffix('.json')
        if not manifest_path.exists():
            return None
        try:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            period = manifest['period']
            month, year = (period.split() + ['', ''])[:2]

            summary_fields = {
                key: int(value)
                for key, value in manifest.get('summary', {}).items()
                if key in SummaryData.__dataclass_fields__
            }
            summary = SummaryData(**summary_fields)

            clients = [
                ClientInfo(
                    name=str(c.get('name', '')),
                    state=str(c.get('state', '')),
                    has_gstr2b=bool(c.get('has_gstr2b')),
                    has_ims=bool(c.get('has_ims')),
                    status=str(c.get('status', '')),
                    issue_type=str(c.get('issue_type', 'None')),
                )
                for c in manifest.get('clients', [])
            ]
            error_patterns = [c.issue_type for c in clients
                              if c.issue_type not in ('None', 'Created')]

            return ComparisonData(
                month=month,
                year=year,
                period=period,
                file_path=str(file_path),
                metrics=summary,
                clients=clients,
                error_patterns=error_patterns,
            )
        except Exception as e:
            logger.warning("Ignoring unusable manifest %s: %s", manifest_path, e)
            return None

    def _parse_report_excel(self, file_path: Path) -> Optional[ComparisonData]:
        """Parse a historical Excel report and extract key metrics."""
        try:
            wb = load_workbook(file_path, data_only=True)
            
            # Extract month/year from filename
            month, year = extract_month_year_from_report(Path(file_path))
            
            # Initialize summary data
            summary = SummaryData()
            
            # Parse Summary sheet
            if 'Summary' in wb.sheetnames:
                summary_sheet = wb['Summary']
                
                # Extract metrics from summary sheet
                for row in range(1, summary_sheet.max_row + 1):
                    cell_a = summary_sheet.cell(row=row, column=1).value
                    cell_b = summary_sheet.cell(row=row, column=2).value
                    
                    if cell_a and cell_b is not None:
                        cell_a_str = str(cell_a).lower()
                        
                        if 'total clients with gstr-2b' in cell_a_str:
                            summary.clients_with_gstr2b = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'total clients with ims reco' in cell_a_str:
                            summary.clients_with_ims = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'clients with both' in cell_a_str:
                            summary.clients_with_both = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'files successfully processed' in cell_a_str:
                            summary.files_processed = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'gstr-2b files created' in cell_a_str:
                            summary.files_created = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'files with errors' in cell_a_str:
                            summary.files_with_errors = int(cell_b) if str(cell_b).isdigit() else 0
                        elif 'extra files found' in cell_a_str:
                            summary.extra_files_count = int(cell_b) if str(cell_b).isdigit() else 0
            
            # Parse client data from Detailed Report
            clients = []
            error_patterns = []
            
            if 'Detailed Report' in wb.sheetnames:
                detail_sheet = wb['Detailed Report']
                
                for row in range(2, detail_sheet.max_row + 1):  # Skip header
                    client_name = detail_sheet.cell(row=row, column=1).value
                    state = detail_sheet.cell(row=row, column=2).value
                    has_gstr = detail_sheet.cell(row=row, column=3).value
                    has_ims = detail_sheet.cell(row=row, column=4).value
                    status = detail_sheet.cell(row=row, column=5).value
                    issue_type = detail_sheet.cell(row=row, column=6).value
                    
                    if client_name:
                        from core.models import ClientInfo
                        clients.append(ClientInfo(
                            name=str(client_name),
                            state=str(state) if state else '',
                            has_gstr2b=str(has_gstr) == 'Yes',
                            has_ims=str(has_ims) == 'Yes',
                            status=str(status) if status else '',
                            issue_type=str(issue_type) if issue_type else 'None'
                        ))
                        
                        # 'Created' is a success outcome — same filter as the
                        # current-period data in file_processor.
                        if issue_type and str(issue_type) not in ('None', 'Created'):
                            error_patterns.append(str(issue_type))

            # Reports generated before the double-count fix counted Warning
            # clients as both processed AND errors in the Summary sheet.
            # Recompute the outcome counts from the per-client rows so old and
            # new reports produce consistent (<=100%) rates.
            if clients:
                summary.files_processed = sum(
                    1 for c in clients if c.issue_type in ('None', 'Warning'))
                summary.files_created = sum(
                    1 for c in clients if c.issue_type == 'Created')
                summary.files_with_errors = sum(
                    1 for c in clients if c.issue_type == 'Error')

            return ComparisonData(
                month=month or '',
                year=year or '',
                period=f"{month} {year}" if month and year else "Unknown",
                file_path=str(file_path),
                metrics=summary,
                clients=clients,
                error_patterns=error_patterns
            )
            
        except Exception as e:
            logger.warning("Could not parse comparison report %s: %s", file_path, e)
            return None
    
    def calculate_efficiency_metrics(self, comparison_data: List[ComparisonData]) -> List[EfficiencyMetrics]:
        """Calculate efficiency metrics for all periods."""
        efficiency_data = []
        
        for data in comparison_data:
            # Total unique clients (not double counting)
            total_clients = len(data.clients)
            if total_clients == 0:
                total_clients = max(data.metrics.clients_with_gstr2b, data.metrics.clients_with_ims, 1)
            
            # Successfully processed = processed + created (both are successful outcomes)
            successfully_completed = data.metrics.files_processed + data.metrics.files_created
            errors = data.metrics.files_with_errors
            
            # Correct success rate calculation
            success_rate = (successfully_completed / total_clients * 100) if total_clients > 0 else 0
            error_rate = (errors / total_clients * 100) if total_clients > 0 else 0
            
            efficiency_data.append(EfficiencyMetrics(
                period=data.period,
                total_clients=total_clients,
                success_rate=success_rate,
                error_rate=error_rate,
                successfully_completed=successfully_completed
            ))
        
        return efficiency_data
    
    def analyze_error_patterns(self, comparison_data: List[ComparisonData]) -> Dict[str, Any]:
        """Analyze error patterns across multiple periods."""
        all_errors = []
        error_by_month = {}
        
        for data in comparison_data:
            period = data.period
            errors = data.error_patterns
            error_by_month[period] = len(errors)
            all_errors.extend(errors)
        
        # Most common error types
        error_counter = Counter(all_errors)
        
        return {
            'error_counter': error_counter,
            'error_by_month': error_by_month,
            'most_common_errors': error_counter.most_common(10)
        }
    
    def track_client_journey(self, comparison_data: List[ComparisonData]) -> Dict[str, Dict[str, str]]:
        """Track clients across multiple periods."""
        all_clients = set()
        client_status = defaultdict(dict)
        
        for data in comparison_data:
            period = data.period
            
            for client in data.clients:
                client_key = client.client_key
                all_clients.add(client_key)
                client_status[client_key][period] = client.issue_type
        
        return dict(client_status)
    
    def generate_action_items(self, latest_data: ComparisonData, 
                            prev_data: Optional[ComparisonData] = None) -> List[str]:
        """Generate action items based on analysis."""
        actions = []
        
        # Client growth analysis
        if prev_data:
            recent_growth = latest_data.metrics.clients_with_gstr2b - prev_data.metrics.clients_with_gstr2b
            if recent_growth > 0:
                actions.append(f"✅ Positive: Client base grew by {recent_growth} clients")
            elif recent_growth < 0:
                actions.append(f"⚠️ Attention: Client base decreased by {abs(recent_growth)} clients")
        
        # Error rate analysis
        total_clients_for_error = len(latest_data.clients)
        if total_clients_for_error == 0:
            total_clients_for_error = max(latest_data.metrics.clients_with_gstr2b, 1)
        
        error_rate = latest_data.metrics.files_with_errors / total_clients_for_error * 100
        if error_rate > 10:
            actions.append(f"🔴 High Priority: Error rate is {error_rate:.1f}% - Investigate common issues")
        elif error_rate > 5:
            actions.append(f"🟡 Medium Priority: Error rate is {error_rate:.1f}% - Monitor closely")
        else:
            actions.append(f"✅ Good: Error rate is {error_rate:.1f}% - Within acceptable range")
        
        # Files created analysis
        files_created = latest_data.metrics.files_created
        if files_created > 0:
            actions.append(f"📋 Process: {files_created} GSTR-2B files created from IMS - Verify accuracy")
        
        # Common errors
        if latest_data.error_patterns:
            error_counter = Counter(latest_data.error_patterns)
            if error_counter:
                most_common = error_counter.most_common(1)[0]
                actions.append(f"🔧 Focus Area: Most common issue is '{most_common[0]}' ({most_common[1]} occurrences)")
        
        return actions
    
    def calculate_trends(self, comparison_data: List[ComparisonData]) -> Dict[str, List[Any]]:
        """Calculate trends across periods."""
        sorted_data = sorted(
            comparison_data,
            key=lambda x: (int(x.year) if str(x.year).isdigit() else 0,
                           month_to_number(x.month))
        )
        
        periods = []
        gstr2b_counts = []
        ims_counts = []
        processed_counts = []
        created_counts = []
        error_counts = []
        growth_percentages = []
        
        prev_total = 0
        for data in sorted_data:
            periods.append(data.period)
            gstr2b_counts.append(data.metrics.clients_with_gstr2b)
            ims_counts.append(data.metrics.clients_with_ims)
            processed_counts.append(data.metrics.files_processed)
            created_counts.append(data.metrics.files_created)
            error_counts.append(data.metrics.files_with_errors)
            
            # Calculate growth percentage
            current_total = data.metrics.clients_with_gstr2b
            if prev_total > 0:
                growth = ((current_total - prev_total) / prev_total) * 100
                growth_percentages.append(growth)
            else:
                growth_percentages.append(0)
            prev_total = current_total
        
        return {
            'periods': periods,
            'gstr2b_counts': gstr2b_counts,
            'ims_counts': ims_counts,
            'processed_counts': processed_counts,
            'created_counts': created_counts,
            'error_counts': error_counts,
            'growth_percentages': growth_percentages
        }