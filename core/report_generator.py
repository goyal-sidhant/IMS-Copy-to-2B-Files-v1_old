# core/report_generator.py
"""Report generation for GST automation tool."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import List, Dict, Any
from collections import Counter, defaultdict
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo

from core.models import ReportData, ClientInfo, SummaryData
from core.chart_generator import ChartGenerator
from core.validators import FileValidator
from core.analyzer import DataAnalyzer
from utils.constants import ExcelColors, SheetNames
from utils.date_utils import month_to_number

class ReportGenerator:
    """Handles Excel report generation."""
    
    def __init__(self):
        self.chart_generator = ChartGenerator()
        self.validator = FileValidator()
        self.analyzer = DataAnalyzer()
    
    def create_detailed_report(self, report_path: Path, report_data: ReportData) -> None:
        """Create a detailed Excel report with multiple sheets, formatting, and comparative analysis."""
        # Create workbook
        wb = Workbook()

        # Sort comparison periods chronologically once, so every sheet below
        # (trends, dashboards, client journey) sees months in real order and
        # [-1]/[-2] mean latest/previous period.
        report_data.comparison_data.sort(key=self._period_sort_key)

        # Define styles
        styles = self._create_styles()
        
        # Remove default sheet
        wb.remove(wb.active)
        
        # Create sheets
        self._create_summary_sheet(wb, report_data, styles)
        self._create_detailed_report_sheet(wb, report_data, styles)
        self._create_error_details_sheet(wb, report_data, styles)
        self._create_extra_files_sheet(wb, report_data, styles)
        
        # Create comparative analysis sheets if data available
        if len(report_data.comparison_data) > 1:
            self._create_monthly_trends_sheet(wb, report_data, styles)
            self._create_error_analytics_sheet(wb, report_data, styles)
            self._create_efficiency_dashboard_sheet(wb, report_data, styles)
            self._create_client_journey_sheet(wb, report_data, styles)
            self._create_executive_dashboard_sheet(wb, report_data, styles)
            self._create_action_items_sheet(wb, report_data, styles)
        
        # Save workbook
        wb.save(report_path)

        # Write the machine-readable sidecar so future comparisons read exact
        # numbers instead of re-interpreting the Excel layout
        self._write_manifest(report_path, report_data)

    def _write_manifest(self, report_path: Path, report_data: ReportData) -> None:
        """Write run.json next to the report. Failure is non-fatal."""
        manifest = {
            'schema_version': 1,
            'period': report_data.month_year,
            'generated_at': report_data.processing_timestamp.isoformat(),
            'summary': asdict(report_data.summary),
            'clients': [
                {
                    'name': c.name,
                    'state': c.state,
                    'has_gstr2b': c.has_gstr2b,
                    'has_ims': c.has_ims,
                    'status': c.status,
                    'issue_type': c.issue_type,
                }
                for c in report_data.client_data
            ],
            'extra_files': list(report_data.extra_files),
        }
        try:
            manifest_path = Path(report_path).with_suffix('.json')
            manifest_path.write_text(
                json.dumps(manifest, indent=1), encoding='utf-8')
        except Exception:
            pass  # the Excel report is the primary artifact
    
    @staticmethod
    def _period_sort_key(data: Dict[str, Any]) -> tuple:
        """Chronological sort key for a comparison-data dict."""
        year = str(data.get('year', '') or '')
        return (int(year) if year.isdigit() else 0,
                month_to_number(data.get('month', '')))

    @staticmethod
    def _current_and_previous(report_data: ReportData) -> tuple:
        """Return (current run entry, chronologically previous entry or None).

        The current run is the entry matching report_data.month_year — after
        the chronological sort it is NOT necessarily last, because the user
        may have selected a later month's report for comparison.
        """
        data = report_data.comparison_data
        idx = len(data) - 1
        for i in range(len(data) - 1, -1, -1):
            if data[i].get('period') == report_data.month_year:
                idx = i
                break
        prev = data[idx - 1] if idx >= 1 else None
        return data[idx], prev

    def _create_styles(self) -> Dict[str, Any]:
        """Create and return all styles used in the report."""
        return {
            'error_fill': PatternFill(start_color=ExcelColors.ERROR_RED, 
                                    end_color=ExcelColors.ERROR_RED, fill_type="solid"),
            'warning_fill': PatternFill(start_color=ExcelColors.WARNING_ORANGE, 
                                      end_color=ExcelColors.WARNING_ORANGE, fill_type="solid"),
            'created_fill': PatternFill(start_color=ExcelColors.CREATED_BLUE, 
                                      end_color=ExcelColors.CREATED_BLUE, fill_type="solid"),
            'header_fill': PatternFill(start_color=ExcelColors.HEADER_BLUE, 
                                     end_color=ExcelColors.HEADER_BLUE, fill_type="solid"),
            'header_font': Font(bold=True, color="FFFFFF"),
            'bold_font': Font(bold=True),
            'error_font': Font(color="FFFFFF", bold=True),
            'warning_font': Font(color="000000", bold=True),
            'created_font': Font(color="000000", bold=True)
        }
    
    def _set_sheet_tab_color(self, sheet, color: str) -> None:
        """Set the tab color for a worksheet."""
        sheet.sheet_properties.tabColor = color
    
    def _create_summary_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Summary sheet."""
        summary_sheet = wb.create_sheet(SheetNames.SUMMARY)
        self._set_sheet_tab_color(summary_sheet, ExcelColors.TAB_BLUE)
        
        # Summary data
        summary = report_data.summary
        summary_info = [
            ["Processing Summary", f"Month/Year: {report_data.month_year}"],
            ["", ""],
            ["Total Clients with GSTR-2B Files", summary.clients_with_gstr2b],
            ["Total Clients with IMS Reco Files", summary.clients_with_ims],
            ["Clients with Both Files", summary.clients_with_both],
            ["Clients with GSTR-2B Only", summary.clients_gstr_only],
            ["Clients with IMS Reco Only", summary.clients_ims_only],
            ["", ""],
            ["Files Successfully Processed", summary.files_processed],
            ["GSTR-2B Files Created from IMS", summary.files_created],
            ["Files with Errors/Issues", summary.files_with_errors],
            ["Extra Files Found", summary.extra_files_count]
        ]
        
        for row, (label, value) in enumerate(summary_info, 1):
            summary_sheet.cell(row=row, column=1, value=label).font = styles['bold_font']
            summary_sheet.cell(row=row, column=2, value=value)
        
        # Adjust column widths
        summary_sheet.column_dimensions['A'].width = 35
        summary_sheet.column_dimensions['B'].width = 20
    
    def _create_detailed_report_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Detailed Report sheet."""
        detail_sheet = wb.create_sheet(SheetNames.DETAILED_REPORT)
        self._set_sheet_tab_color(detail_sheet, ExcelColors.TAB_BLUE)
        
        # Headers
        headers = ["Client Name", "State", "GSTR-2B Available", "IMS Reco Available", 
                  "Processing Status", "Issue Type"]
        for col, header in enumerate(headers, 1):
            cell = detail_sheet.cell(row=1, column=col, value=header)
            cell.fill = styles['header_fill']
            cell.font = styles['header_font']
            cell.alignment = Alignment(horizontal="center")
        
        # Data rows
        for row, client in enumerate(report_data.client_data, 2):
            data_row = [
                client.name,
                client.state,
                "Yes" if client.has_gstr2b else "No",
                "Yes" if client.has_ims else "No",
                client.status,
                client.issue_type
            ]
            
            for col, value in enumerate(data_row, 1):
                cell = detail_sheet.cell(row=row, column=col, value=value)
                
                # Apply color coding based on issue type
                if client.issue_type == "Error":
                    cell.fill = styles['error_fill']
                    cell.font = styles['error_font']
                elif client.issue_type == "Warning":
                    cell.fill = styles['warning_fill']
                    cell.font = styles['warning_font']
                elif client.issue_type == "Created":
                    cell.fill = styles['created_fill']
                    cell.font = styles['created_font']
        
        # Adjust column widths
        for col in range(1, 7):
            detail_sheet.column_dimensions[get_column_letter(col)].width = 25
    
    def _create_error_details_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Error Details sheet."""
        error_clients = [c for c in report_data.client_data if c.issue_type in ["Error", "Warning"]]
        
        if not error_clients:
            return
            
        error_sheet = wb.create_sheet(SheetNames.ERROR_DETAILS)
        self._set_sheet_tab_color(error_sheet, ExcelColors.TAB_BLUE)
        
        # Headers
        error_headers = ["Client Name", "State", "Issue Type", "Description", "Suggested Fixes"]
        for col, header in enumerate(error_headers, 1):
            cell = error_sheet.cell(row=1, column=col, value=header)
            cell.fill = styles['header_fill']
            cell.font = styles['header_font']
            cell.alignment = Alignment(horizontal="center")
        
        # Error details
        for row, client in enumerate(error_clients, 2):
            error_details = self.validator.get_error_details(client.error_code, client.status)
            
            error_sheet.cell(row=row, column=1, value=client.name)
            error_sheet.cell(row=row, column=2, value=client.state)
            error_sheet.cell(row=row, column=3, value=client.issue_type)
            error_sheet.cell(row=row, column=4, value=client.status)
            error_sheet.cell(row=row, column=5, value=error_details['formatted_message'])
            
            # Apply appropriate coloring
            for col in range(1, 6):
                cell = error_sheet.cell(row=row, column=col)
                if client.issue_type == "Error":
                    cell.fill = styles['error_fill']
                    cell.font = styles['error_font']
                else:
                    cell.fill = styles['warning_fill']
                    cell.font = styles['warning_font']
        
        # Adjust column widths
        error_sheet.column_dimensions['A'].width = 20
        error_sheet.column_dimensions['B'].width = 15
        error_sheet.column_dimensions['C'].width = 15
        error_sheet.column_dimensions['D'].width = 30
        error_sheet.column_dimensions['E'].width = 50
    
    def _create_extra_files_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Extra Files sheet."""
        if not report_data.extra_files:
            return
            
        extra_sheet = wb.create_sheet(SheetNames.EXTRA_FILES)
        self._set_sheet_tab_color(extra_sheet, ExcelColors.TAB_BLUE)
        
        # Header
        extra_sheet.cell(row=1, column=1, value="Extra Files Found").fill = styles['header_fill']
        extra_sheet.cell(row=1, column=1).font = styles['header_font']
        
        # List extra files
        for row, filename in enumerate(report_data.extra_files, 2):
            cell = extra_sheet.cell(row=row, column=1, value=filename)
            cell.fill = styles['warning_fill']
            cell.font = styles['warning_font']
        
        extra_sheet.column_dimensions['A'].width = 50
    
    def _create_monthly_trends_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Monthly Trends sheet."""
        trends_sheet = wb.create_sheet(SheetNames.MONTHLY_TRENDS)
        self._set_sheet_tab_color(trends_sheet, ExcelColors.TAB_GREEN)
        
        # comparison_data is already sorted chronologically in create_detailed_report
        sorted_data = report_data.comparison_data

        # Create trends table
        trend_headers = ["Period", "Clients with GSTR-2B", "Clients with IMS", 
                        "Files Processed", "Files Created", "Errors", "Growth %"]
        for col, header in enumerate(trend_headers, 1):
            cell = trends_sheet.cell(row=1, column=col, value=header)
            cell.fill = styles['header_fill']
            cell.font = styles['header_font']
        
        prev_total = 0
        for row, data in enumerate(sorted_data, 2):
            trends_sheet.cell(row=row, column=1, value=data.get('period', 'Unknown'))
            trends_sheet.cell(row=row, column=2, value=data.get('clients_with_gstr2b', 0))
            trends_sheet.cell(row=row, column=3, value=data.get('clients_with_ims', 0))
            trends_sheet.cell(row=row, column=4, value=data.get('files_processed', 0))
            trends_sheet.cell(row=row, column=5, value=data.get('files_created', 0))
            trends_sheet.cell(row=row, column=6, value=data.get('files_with_errors', 0))
            
            # Calculate growth percentage
            current_total = data.get('clients_with_gstr2b', 0)
            if prev_total > 0:
                growth = ((current_total - prev_total) / prev_total) * 100
                trends_sheet.cell(row=row, column=7, value=f"{growth:.1f}%")
            else:
                trends_sheet.cell(row=row, column=7, value="N/A")
            prev_total = current_total
        
        # Adjust column widths
        for col in range(1, 8):
            trends_sheet.column_dimensions[get_column_letter(col)].width = 15
        
        # Add charts
        self.chart_generator.add_trends_charts(trends_sheet, len(sorted_data) + 1)
    
    def _create_error_analytics_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Error Analytics sheet."""
        error_analytics_sheet = wb.create_sheet(SheetNames.ERROR_ANALYTICS)
        self._set_sheet_tab_color(error_analytics_sheet, ExcelColors.TAB_GREEN)
        
        # Analyze error patterns
        all_errors = []
        error_by_month = {}
        
        for data in report_data.comparison_data:
            period = data.get('period', 'Unknown')
            errors = data.get('error_patterns', [])
            error_by_month[period] = len(errors)
            all_errors.extend(errors)
        
        # Most common error types
        error_counter = Counter(all_errors)
        
        # Headers
        error_analytics_sheet.cell(row=1, column=1, value="Error Analytics Summary").font = styles['bold_font']
        error_analytics_sheet.cell(row=3, column=1, value="Most Common Error Types").font = styles['bold_font']
        
        row = 4
        for error_type, count in error_counter.most_common(10):
            error_analytics_sheet.cell(row=row, column=1, value=error_type)
            error_analytics_sheet.cell(row=row, column=2, value=count)
            row += 1
        
        # Error trends by month
        error_analytics_sheet.cell(row=row+2, column=1, value="Error Count by Month").font = styles['bold_font']
        row += 3
        
        for period, count in error_by_month.items():
            error_analytics_sheet.cell(row=row, column=1, value=period)
            error_analytics_sheet.cell(row=row, column=2, value=count)
            row += 1
        
        # Adjust column widths
        error_analytics_sheet.column_dimensions['A'].width = 30
        error_analytics_sheet.column_dimensions['B'].width = 15
        
        # Add charts
        self.chart_generator.add_error_analytics_charts(
            error_analytics_sheet, 
            len(error_counter.most_common(5)),
            len(error_by_month)
        )
    
    def _create_efficiency_dashboard_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Efficiency Dashboard sheet."""
        efficiency_sheet = wb.create_sheet(SheetNames.EFFICIENCY_DASHBOARD)
        self._set_sheet_tab_color(efficiency_sheet, ExcelColors.TAB_GREEN)
        
        # Convert comparison data to proper format for analyzer
        comparison_data = []
        for data in report_data.comparison_data:
            from core.models import ComparisonData, SummaryData
            summary = SummaryData(
                clients_with_gstr2b=data.get('clients_with_gstr2b', 0),
                clients_with_ims=data.get('clients_with_ims', 0),
                clients_with_both=data.get('clients_with_both', 0),
                files_processed=data.get('files_processed', 0),
                files_created=data.get('files_created', 0),
                files_with_errors=data.get('files_with_errors', 0)
            )
            
            clients = []
            for client_dict in data.get('clients', []):
                clients.append(ClientInfo(
                    name=client_dict.get('name', ''),
                    state=client_dict.get('state', ''),
                    issue_type=client_dict.get('issue_type', 'None')
                ))
            
            comparison_data.append(ComparisonData(
                month=data.get('month', ''),
                year=data.get('year', ''),
                period=data.get('period', ''),
                file_path=data.get('file_path', ''),
                metrics=summary,
                clients=clients
            ))
        
        # Calculate efficiency metrics
        efficiency_data = self.analyzer.calculate_efficiency_metrics(comparison_data)
        
        # Headers
        eff_headers = ["Period", "Total Clients", "Success Rate %", "Error Rate %", "Files Completed"]
        for col, header in enumerate(eff_headers, 1):
            cell = efficiency_sheet.cell(row=1, column=col, value=header)
            cell.fill = styles['header_fill']
            cell.font = styles['header_font']
        
        # Data — rates are written as numbers (with a % display format) so the
        # charts referencing these columns can actually plot them.
        for row, data in enumerate(efficiency_data, 2):
            efficiency_sheet.cell(row=row, column=1, value=data.period)
            efficiency_sheet.cell(row=row, column=2, value=data.total_clients)
            success_cell = efficiency_sheet.cell(row=row, column=3, value=round(data.success_rate, 1))
            success_cell.number_format = '0.0"%"'
            error_cell = efficiency_sheet.cell(row=row, column=4, value=round(data.error_rate, 1))
            error_cell.number_format = '0.0"%"'
            efficiency_sheet.cell(row=row, column=5, value=data.successfully_completed)
        
        # Adjust column widths
        for col in range(1, 6):
            efficiency_sheet.column_dimensions[get_column_letter(col)].width = 15
        
        # Add charts
        self.chart_generator.add_efficiency_charts(efficiency_sheet, len(efficiency_data) + 1)
    
    def _create_client_journey_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Client Journey Tracker sheet."""
        client_journey_sheet = wb.create_sheet(SheetNames.CLIENT_JOURNEY)
        self._set_sheet_tab_color(client_journey_sheet, ExcelColors.TAB_GREEN)
        
        # Track clients across months
        all_clients = set()
        client_status = defaultdict(dict)
        
        for data in report_data.comparison_data:
            period = data.get('period', 'Unknown')
            clients = data.get('clients', [])
            
            for client in clients:
                client_key = f"{client.get('name', '')}-{client.get('state', '')}"
                all_clients.add(client_key)
                client_status[client_key][period] = client.get('issue_type', 'None')
        
        # Create client journey table
        periods = [data.get('period', 'Unknown') for data in report_data.comparison_data]
        
        # Headers
        client_journey_sheet.cell(row=1, column=1, value="Client Name").fill = styles['header_fill']
        client_journey_sheet.cell(row=1, column=1).font = styles['header_font']
        
        for col, period in enumerate(periods, 2):
            cell = client_journey_sheet.cell(row=1, column=col, value=period)
            cell.fill = styles['header_fill']
            cell.font = styles['header_font']
        
        # Data
        for row, client in enumerate(sorted(all_clients), 2):
            client_journey_sheet.cell(row=row, column=1, value=client)
            
            for col, period in enumerate(periods, 2):
                status = client_status[client].get(period, "No GSTR-2B Created")
                
                # Improve status terminology
                if status == "None":
                    display_status = "GSTR-2B Processed Successfully"
                elif status == "Error":
                    display_status = "🔴 Issues Found"
                elif status == "Warning":
                    display_status = "🟡 Needs Attention"
                elif status == "Created":
                    display_status = "GSTR-2B Created from IMS"
                elif status == "Not Present":
                    display_status = "No GSTR-2B Created"
                else:
                    display_status = status
                
                cell = client_journey_sheet.cell(row=row, column=col, value=display_status)
                
                # Color code based on status
                if status == "Error":
                    cell.fill = styles['error_fill']
                elif status == "Warning":
                    cell.fill = styles['warning_fill']
                elif status == "Created":
                    cell.fill = styles['created_fill']
        
        # Adjust column widths
        client_journey_sheet.column_dimensions['A'].width = 30
        for col in range(2, len(periods) + 2):
            client_journey_sheet.column_dimensions[get_column_letter(col)].width = 12
    
    def _create_executive_dashboard_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Executive Dashboard sheet."""
        exec_sheet = wb.create_sheet(SheetNames.EXECUTIVE_DASHBOARD)
        self._set_sheet_tab_color(exec_sheet, ExcelColors.TAB_ORANGE)
        
        # Current run and the chronologically previous period
        latest_data, prev_data = self._current_and_previous(report_data)
        prev_data = prev_data or {}
        
        # Calculate correct success rate
        latest_total_clients = len(latest_data.get('clients', []))
        if latest_total_clients == 0:
            latest_total_clients = max(latest_data.get('clients_with_gstr2b', 1), 1)
        
        latest_successful = latest_data.get('files_processed', 0) + latest_data.get('files_created', 0)
        latest_success_rate = (latest_successful / latest_total_clients * 100) if latest_total_clients > 0 else 0
        
        exec_summary = [
            ["EXECUTIVE DASHBOARD", ""],
            ["", ""],
            ["Current Period", latest_data.get('period', 'Unknown')],
            ["Total Clients (GSTR-2B)", latest_data.get('clients_with_gstr2b', 0)],
            ["Processing Success Rate", f"{latest_success_rate:.1f}%"],
            ["Files Created from IMS", latest_data.get('files_created', 0)],
            ["Error Rate", f"{(latest_data.get('files_with_errors', 0) / latest_total_clients * 100):.1f}%"],
            ["", ""],
            ["TRENDS", ""],
            ["Client Growth (vs prev month)", f"{latest_data.get('clients_with_gstr2b', 0) - prev_data.get('clients_with_gstr2b', 0):+d}" if prev_data else "N/A"],
            ["Error Reduction (vs prev month)", f"{prev_data.get('files_with_errors', 0) - latest_data.get('files_with_errors', 0):+d}" if prev_data else "N/A"],
        ]
        
        for row, (label, value) in enumerate(exec_summary, 1):
            exec_sheet.cell(row=row, column=1, value=label).font = styles['bold_font']
            exec_sheet.cell(row=row, column=2, value=value)
        
        # Adjust column widths
        exec_sheet.column_dimensions['A'].width = 30
        exec_sheet.column_dimensions['B'].width = 20
        
        # Add charts
        self.chart_generator.add_executive_charts(
            exec_sheet, latest_data, report_data.comparison_data, len(exec_summary)
        )
    
    def _create_action_items_sheet(self, wb: Workbook, report_data: ReportData, styles: Dict) -> None:
        """Create Action Items sheet."""
        action_sheet = wb.create_sheet(SheetNames.ACTION_ITEMS)
        self._set_sheet_tab_color(action_sheet, ExcelColors.TAB_ORANGE)
        
        # Current run and the chronologically previous period
        latest_data, prev_data = self._current_and_previous(report_data)
        
        # Convert to proper format for analyzer
        from core.models import ComparisonData, SummaryData
        latest_summary = SummaryData(
            clients_with_gstr2b=latest_data.get('clients_with_gstr2b', 0),
            clients_with_ims=latest_data.get('clients_with_ims', 0),
            files_processed=latest_data.get('files_processed', 0),
            files_created=latest_data.get('files_created', 0),
            files_with_errors=latest_data.get('files_with_errors', 0)
        )
        
        latest_comparison = ComparisonData(
            month=latest_data.get('month', ''),
            year=latest_data.get('year', ''),
            period=latest_data.get('period', ''),
            file_path='',
            metrics=latest_summary,
            clients=[],
            error_patterns=latest_data.get('error_patterns', [])
        )
        
        prev_comparison = None
        if prev_data:
            prev_summary = SummaryData(
                clients_with_gstr2b=prev_data.get('clients_with_gstr2b', 0)
            )
            prev_comparison = ComparisonData(
                month='', year='', period='', file_path='',
                metrics=prev_summary, clients=[], error_patterns=[]
            )
        
        # Generate action items
        actions = self.analyzer.generate_action_items(latest_comparison, prev_comparison)
        
        # Display action items
        action_sheet.cell(row=1, column=1, value="ACTION ITEMS & RECOMMENDATIONS").font = styles['bold_font']
        
        for row, action in enumerate(actions, 3):
            action_sheet.cell(row=row, column=1, value=action)
        
        action_sheet.column_dimensions['A'].width = 80