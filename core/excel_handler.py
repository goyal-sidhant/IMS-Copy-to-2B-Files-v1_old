# core/excel_handler.py
"""Excel handling operations for GST automation tool."""

import datetime
import os
import threading
from pathlib import Path
from typing import Optional, Tuple, Any
from copy import copy
from openpyxl import load_workbook, Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import PatternFill, Font, Alignment

from core.models import ProcessingResult
from utils.file_utils import extract_client_info

class ExcelHandler:
    """Handles Excel file operations."""

    @staticmethod
    def save_workbook_atomic(workbook: Workbook, output_path: Path) -> None:
        """Save via temp-file-then-rename so an interrupted or failed save can
        never leave a truncated file at the final path. The temp name is
        unique per process/thread so concurrent writers cannot collide."""
        tmp_path = output_path.with_name(
            f"{output_path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
        try:
            workbook.save(tmp_path)
            os.replace(tmp_path, output_path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def copy_sheet_with_formatting(self, source_wb: Workbook, source_sheet_name: str,
                                   target_wb: Workbook, target_sheet_name: str) -> Any:
        """Copy a worksheet from one workbook to another, preserving all formatting."""
        # Get source sheet
        source_sheet = source_wb[source_sheet_name]
        
        # Create a new sheet in target workbook or use existing
        if target_sheet_name in target_wb.sheetnames:
            target_wb.remove(target_wb[target_sheet_name])
        
        target_sheet = target_wb.create_sheet(target_sheet_name)
        
        # Copy column dimensions
        for col in range(1, source_sheet.max_column + 1):
            col_letter = get_column_letter(col)
            target_sheet.column_dimensions[col_letter].width = source_sheet.column_dimensions[col_letter].width
        
        # Copy row dimensions
        for row in range(1, source_sheet.max_row + 1):
            if row in source_sheet.row_dimensions:
                target_sheet.row_dimensions[row].height = source_sheet.row_dimensions[row].height
        
        # Copy cell by cell including values, styles, and formatting.
        # This must happen BEFORE merging: once a range is merged, its covered
        # cells become read-only MergedCell objects and assigning .value raises.
        for row in source_sheet.rows:
            for cell in row:
                new_cell = target_sheet.cell(row=cell.row, column=cell.column)

                # Copy value
                new_cell.value = cell.value

                # Copy style
                if cell.has_style:
                    new_cell.font = copy(cell.font)
                    new_cell.border = copy(cell.border)
                    new_cell.fill = copy(cell.fill)
                    new_cell.number_format = cell.number_format
                    new_cell.protection = copy(cell.protection)
                    new_cell.alignment = copy(cell.alignment)

        # Copy merged cells (after values/styles are in place)
        for merged_cell_range in source_sheet.merged_cells.ranges:
            target_sheet.merge_cells(str(merged_cell_range))

        return target_sheet
    
    def is_cell_in_merged_range(self, sheet, row: int, col: int) -> Tuple[bool, int, int]:
        """Check if a cell is part of a merged range and return the top-left cell coordinates."""
        for merged_range in sheet.merged_cells.ranges:
            if (merged_range.min_row <= row <= merged_range.max_row and 
                merged_range.min_col <= col <= merged_range.max_col):
                return True, merged_range.min_row, merged_range.min_col
        return False, row, col
    
    def find_template_gstr2b(self, input_path: Path, month: str, year: str) -> Optional[Path]:
        """Find a suitable GSTR-2B file to use as template for creating new files."""
        from utils.file_utils import check_file_month
        
        gstr2b_files = [f for f in input_path.glob("GSTR2B-*.xlsx") 
                        if check_file_month(f.stem, month, year)]
        
        if gstr2b_files:
            # Return the first available GSTR-2B file as template
            return gstr2b_files[0]
        return None
    
    def create_gstr2b_from_ims(self, ims_file: Path, output_folder: Path, 
                              month: str, year: str, template_file: Optional[Path] = None) -> ProcessingResult:
        """Create a GSTR-2B file from IMS Reco file using an existing GSTR-2B as template."""
        try:
            # Extract client info from IMS filename
            client_name, state = extract_client_info(ims_file.stem, "IMS")
            if not client_name or not state:
                return ProcessingResult(
                    success=False,
                    message="Could not extract client info from IMS filename",
                    error_code="filename_parse_error"
                )
            
            # Create new GSTR-2B filename
            gstr2b_filename = f"GSTR2B-{client_name}-{state}-{month} {year}.xlsx"
            output_path = output_folder / gstr2b_filename
            
            # Load IMS file
            ims_wb = load_workbook(ims_file)

            # Without an IMS sheet there is nothing to transplant — and when a
            # template is used, skipping this check would silently keep the
            # template client's IMS sheet in the new file.
            if "IMS" not in ims_wb.sheetnames:
                return ProcessingResult(
                    success=False,
                    message="IMS sheet not found in IMS Reco file",
                    error_code="ims_sheet_missing"
                )

            if template_file and template_file.exists():
                # Use existing GSTR-2B file as template
                new_wb = load_workbook(template_file)
                
                # Clear data from all sheets except keep structure
                for sheet_name in new_wb.sheetnames:
                    sheet = new_wb[sheet_name]
                    if sheet_name.lower() not in ['ims']:  # Don't clear IMS sheet if it exists
                        # Track which merged cells we've already cleared
                        cleared_merged_cells = set()
                        
                        # Clear only data cells, keep headers and formatting
                        for row in range(2, sheet.max_row + 1):  # Start from row 2 to keep headers
                            for col in range(1, sheet.max_column + 1):
                                # Check if cell is part of merged range
                                is_merged, top_row, top_col = self.is_cell_in_merged_range(sheet, row, col)
                                
                                if is_merged:
                                    # Only clear the top-left cell of merged range once
                                    merged_key = (top_row, top_col)
                                    if merged_key not in cleared_merged_cells and top_row >= 2:
                                        sheet.cell(row=top_row, column=top_col).value = None
                                        cleared_merged_cells.add(merged_key)
                                else:
                                    # Clear non-merged cells normally
                                    cell = sheet.cell(row=row, column=col)
                                    cell.value = None
            else:
                # Create basic workbook if no template available
                new_wb = Workbook()
                new_wb.remove(new_wb.active)
                gstr_sheet = new_wb.create_sheet("GSTR-2B")
                
                # Add basic headers
                headers = ["GSTIN", "Trade Name", "Period", "Invoice Number", "Invoice Date", 
                          "Invoice Value", "Taxable Value", "IGST", "CGST", "SGST", "CESS"]
                for col, header in enumerate(headers, 1):
                    gstr_sheet.cell(row=1, column=col, value=header)
            
            # Copy IMS sheet (presence verified above)
            self.copy_sheet_with_formatting(ims_wb, "IMS", new_wb, "IMS")
            
            # Populate Overview sheet with proper data
            self._populate_overview_sheet(new_wb, ims_wb, client_name, month, year)
            
            # Save the new file
            self.save_workbook_atomic(new_wb, output_path)
            return ProcessingResult(
                success=True,
                message="GSTR-2B file created successfully from IMS Reco with populated Overview",
                output_path=output_path
            )
            
        except Exception as e:
            return ProcessingResult(
                success=False,
                message=f"Error creating GSTR-2B from IMS: {str(e)}",
                error_code="creation_error"
            )
    
    def _populate_overview_sheet(self, new_wb: Workbook, ims_wb: Workbook, 
                                client_name: str, month: str, year: str) -> None:
        """Populate the Overview sheet with proper data."""
        if "Overview" not in new_wb.sheetnames:
            return
            
        overview_sheet = new_wb["Overview"]
        
        # Extract client data from IMS Reco Overview sheet if available
        client_name_display = ""
        client_gstin = ""
        
        if "Overview" in ims_wb.sheetnames:
            ims_overview = ims_wb["Overview"]
            try:
                # Get client name from C5 of IMS Overview
                if ims_overview.cell(row=5, column=3).value:
                    client_name_display = str(ims_overview.cell(row=5, column=3).value)
                
                # Get GSTIN from C7 of IMS Overview
                if ims_overview.cell(row=7, column=3).value:
                    client_gstin = str(ims_overview.cell(row=7, column=3).value)
            except Exception:
                pass
        
        # If no client data found from IMS, use extracted client name from filename
        if not client_name_display:
            client_name_display = client_name or "Client Name Not Available"
        
        # Populate the Overview sheet
        try:
            # B Column - Hardcoded labels
            overview_sheet.cell(row=2, column=2, value="Goyal Tax Services Private Limited")
            overview_sheet.cell(row=5, column=2, value="Company Name")
            overview_sheet.cell(row=6, column=2, value="Contents")
            overview_sheet.cell(row=7, column=2, value="Company GSTIN")
            overview_sheet.cell(row=8, column=2, value="Period")
            overview_sheet.cell(row=9, column=2, value="Creation Time")
            
            # C Column - Dynamic data
            overview_sheet.cell(row=5, column=3, value=client_name_display)
            overview_sheet.cell(row=6, column=3, value="GSTR-2B Data - Net")
            overview_sheet.cell(row=7, column=3, value=client_gstin)
            overview_sheet.cell(row=8, column=3, value=f"{month} {year}")
            
            # Current date and time
            current_datetime = datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
            overview_sheet.cell(row=9, column=3, value=current_datetime)
            
        except Exception:
            # Overview is cosmetic metadata — a failed write here should not
            # fail the whole file creation.
            pass
    
    def merge_ims_into_gstr2b(self, gstr_file: Path, ims_file: Path, output_file: Path) -> ProcessingResult:
        """Merge IMS sheet from IMS Reco file into GSTR-2B file."""
        try:
            # Load both files
            gstr_wb = load_workbook(gstr_file)
            ims_wb = load_workbook(ims_file)
            
            # Check if IMS sheet exists
            if "IMS" not in ims_wb.sheetnames:
                return ProcessingResult(
                    success=False,
                    message="IMS sheet not found in IMS Reco file",
                    error_code="ims_sheet_missing"
                )
            
            # Copy IMS sheet
            self.copy_sheet_with_formatting(ims_wb, "IMS", gstr_wb, "IMS")
            
            # Save the merged file
            self.save_workbook_atomic(gstr_wb, output_file)
            
            return ProcessingResult(
                success=True,
                message="Successfully processed - IMS merged into GSTR-2B",
                output_path=output_file
            )
            
        except PermissionError:
            return ProcessingResult(
                success=False,
                message="File is locked or permission denied",
                error_code="file_locked"
            )
        except Exception as e:
            return ProcessingResult(
                success=False,
                message=f"Processing Error: {str(e)}",
                error_code="general_error"
            )
    
    def set_sheet_tab_color(self, sheet, color: str) -> None:
        """Set the tab color for a worksheet."""
        sheet.sheet_properties.tabColor = color