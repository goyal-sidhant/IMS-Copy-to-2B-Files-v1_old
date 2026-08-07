# core/chart_generator.py
"""Chart generation for Excel reports."""

from typing import Optional, Any
from openpyxl.chart import LineChart, BarChart, PieChart, Reference
from openpyxl.worksheet.worksheet import Worksheet

from core.models import ChartConfig

class ChartGenerator:
    """Handles chart creation for Excel reports."""
    
    def create_chart(self, sheet: Worksheet, config: ChartConfig) -> Optional[Any]:
        """Create a chart in the worksheet based on configuration."""
        if config.chart_type == "line":
            chart = LineChart()
        elif config.chart_type == "bar":
            chart = BarChart()
        elif config.chart_type == "pie":
            chart = PieChart()
        else:
            return None
        
        chart.title = config.title
        
        if config.x_label and hasattr(chart, 'x_axis'):
            chart.x_axis.title = config.x_label
        if config.y_label and hasattr(chart, 'y_axis'):
            chart.y_axis.title = config.y_label
        
        if config.data_range:
            chart.add_data(config.data_range)
        
        sheet.add_chart(chart, config.position)
        return chart
    
    def add_trends_charts(self, sheet: Worksheet, data_rows: int) -> None:
        """Add trend charts to Monthly Trends sheet."""
        if data_rows <= 2:
            return
            
        # Client Growth Chart
        chart1 = LineChart()
        chart1.title = "Client Growth Trend"
        chart1.y_axis.title = "Number of Clients"
        chart1.x_axis.title = "Period"
        
        # GSTR-2B clients data
        data_ref1 = Reference(sheet, min_col=2, min_row=1, max_row=data_rows)
        cats_ref = Reference(sheet, min_col=1, min_row=2, max_row=data_rows)
        chart1.add_data(data_ref1, titles_from_data=True)
        chart1.set_categories(cats_ref)
        
        # IMS clients data
        data_ref2 = Reference(sheet, min_col=3, min_row=1, max_row=data_rows)
        chart1.add_data(data_ref2, titles_from_data=True)
        
        sheet.add_chart(chart1, "I2")
        
        # Files Processing Chart
        chart2 = BarChart()
        chart2.title = "Files Processed vs Created"
        chart2.y_axis.title = "Number of Files"
        chart2.x_axis.title = "Period"
        
        # Files processed
        data_ref3 = Reference(sheet, min_col=4, min_row=1, max_row=data_rows)
        chart2.add_data(data_ref3, titles_from_data=True)
        chart2.set_categories(cats_ref)
        
        # Files created
        data_ref4 = Reference(sheet, min_col=5, min_row=1, max_row=data_rows)
        chart2.add_data(data_ref4, titles_from_data=True)
        
        sheet.add_chart(chart2, "I18")
    
    def add_error_analytics_charts(self, sheet: Worksheet, 
                                 top_errors_count: int, 
                                 error_by_month_count: int) -> None:
        """Add charts to Error Analytics sheet."""
        if top_errors_count == 0 or error_by_month_count <= 1:
            return
            
        # Most Common Errors Pie Chart
        chart1 = PieChart()
        chart1.title = "Most Common Error Types"
        
        # Data for pie chart (top 5 errors)
        start_row = 4
        end_row = start_row + min(top_errors_count, 5) - 1
        
        data_ref = Reference(sheet, min_col=2, min_row=start_row, max_row=end_row)
        labels_ref = Reference(sheet, min_col=1, min_row=start_row, max_row=end_row)
        chart1.add_data(data_ref)
        chart1.set_categories(labels_ref)
        
        sheet.add_chart(chart1, "D4")
        
        # Error Trend Chart
        chart2 = LineChart()
        chart2.title = "Error Count by Month"
        chart2.y_axis.title = "Number of Errors"
        chart2.x_axis.title = "Period"
        
        # Find where error by month data starts
        month_start_row = top_errors_count + 7
        month_end_row = month_start_row + error_by_month_count - 1
        
        data_ref2 = Reference(sheet, min_col=2, min_row=month_start_row, max_row=month_end_row)
        cats_ref2 = Reference(sheet, min_col=1, min_row=month_start_row, max_row=month_end_row)
        chart2.add_data(data_ref2)
        chart2.set_categories(cats_ref2)
        
        sheet.add_chart(chart2, "D20")
    
    def add_efficiency_charts(self, sheet: Worksheet, data_rows: int) -> None:
        """Add charts to Efficiency Dashboard."""
        if data_rows <= 2:
            return
            
        # Success Rate Chart
        chart1 = LineChart()
        chart1.title = "Processing Success Rate Trend"
        chart1.y_axis.title = "Success Rate %"
        chart1.x_axis.title = "Period"
        
        # Data for chart (periods and success rates)
        data_ref = Reference(sheet, min_col=3, min_row=1, max_row=data_rows)
        cats_ref = Reference(sheet, min_col=1, min_row=2, max_row=data_rows)
        chart1.add_data(data_ref, titles_from_data=True)
        chart1.set_categories(cats_ref)
        
        sheet.add_chart(chart1, "G2")
        
        # Files Completed Chart
        chart2 = BarChart()
        chart2.title = "Files Completed by Month"
        chart2.y_axis.title = "Files Completed"
        chart2.x_axis.title = "Period"
        
        data_ref2 = Reference(sheet, min_col=5, min_row=1, max_row=data_rows)
        chart2.add_data(data_ref2, titles_from_data=True)
        chart2.set_categories(cats_ref)
        
        sheet.add_chart(chart2, "G18")
    
    def add_executive_charts(self, sheet: Worksheet, latest_data: dict, 
                           comparison_data: list, exec_summary_rows: int) -> None:
        """Add charts to Executive Dashboard."""
        if len(comparison_data) <= 1:
            return
            
        # KPI Summary Chart
        chart1 = BarChart()
        chart1.title = "Current Month KPIs"
        
        # Create KPI data in the sheet
        kpi_start_row = exec_summary_rows + 3
        sheet.cell(row=kpi_start_row, column=1, value="Total Clients")
        sheet.cell(row=kpi_start_row, column=2, value=latest_data.get('clients_with_gstr2b', 0))
        
        sheet.cell(row=kpi_start_row+1, column=1, value="Files Processed")
        sheet.cell(row=kpi_start_row+1, column=2, value=latest_data.get('files_processed', 0))
        
        sheet.cell(row=kpi_start_row+2, column=1, value="Files Created")
        sheet.cell(row=kpi_start_row+2, column=2, value=latest_data.get('files_created', 0))
        
        sheet.cell(row=kpi_start_row+3, column=1, value="Errors")
        sheet.cell(row=kpi_start_row+3, column=2, value=latest_data.get('files_with_errors', 0))
        
        # Chart for KPIs
        data_ref = Reference(sheet, min_col=2, min_row=kpi_start_row, max_row=kpi_start_row+3)
        labels_ref = Reference(sheet, min_col=1, min_row=kpi_start_row, max_row=kpi_start_row+3)
        chart1.add_data(data_ref)
        chart1.set_categories(labels_ref)
        
        sheet.add_chart(chart1, "D2")
        
        # Growth Trend Chart (last 6 months)
        chart2 = LineChart()
        chart2.title = "6-Month Client Growth Trend"
        chart2.y_axis.title = "Number of Clients"
        chart2.x_axis.title = "Period"
        
        # comparison_data arrives sorted chronologically (report_generator sorts
        # it once in create_detailed_report), so the last 6 entries really are
        # the most recent 6 periods.
        recent_data = comparison_data[-6:] if len(comparison_data) >= 6 else comparison_data
        trend_start_row = kpi_start_row + 6
        
        sheet.cell(row=trend_start_row, column=1, value="Period")
        sheet.cell(row=trend_start_row, column=2, value="Clients")
        
        for i, data in enumerate(recent_data):
            sheet.cell(row=trend_start_row+1+i, column=1, value=data.get('period', 'Unknown'))
            sheet.cell(row=trend_start_row+1+i, column=2, value=data.get('clients_with_gstr2b', 0))
        
        data_ref2 = Reference(sheet, min_col=2, min_row=trend_start_row, max_row=trend_start_row+len(recent_data))
        cats_ref2 = Reference(sheet, min_col=1, min_row=trend_start_row+1, max_row=trend_start_row+len(recent_data))
        chart2.add_data(data_ref2, titles_from_data=True)
        chart2.set_categories(cats_ref2)
        
        sheet.add_chart(chart2, "D18")