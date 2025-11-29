import json
from pathlib import Path
from typing import Dict, Any, List
from collections import defaultdict

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    raise SystemExit("Please install openpyxl: pip install openpyxl")

def generate_excel(output_path: Path, data_by_part: Dict[str, Dict[str, Any]]) -> Path:
    """
    Generates an Excel file from a dictionary of data grouped by part number,
    aggregating component totals and detailing P-file specific metrics.
    """
    if not data_by_part:
        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["Part_Number", "No Data"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        return output_path

    # Define keys that should be shown individually for each P-file
    P_INDIVIDUAL_KEYS = ["Number", "welding_perimeter", "longueur", "largeur"]
    
    # Collect all unique file keys (P01, A01, etc.)
    all_file_keys = set()
    for part_data in data_by_part.values():
        all_file_keys.update(part_data.keys())

    all_p_keys = sorted([k for k in all_file_keys if k.startswith("P")])
    # all_a_keys = sorted([k for k in all_file_keys if k.startswith("A")]) # Not directly used for columns anymore

    # Collect all component keys (excluding P_INDIVIDUAL_KEYS and 'page' if present)
    all_component_keys = set()
    for part_data in data_by_part.values():
        for file_data in part_data.values():
            for k in file_data.keys():
                if k not in P_INDIVIDUAL_KEYS and k != "page": # 'page' should not be present in file_data, but as a safeguard.
                    all_component_keys.add(k)
    
    sorted_component_keys = sorted(list(all_component_keys))

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    # --- Build Headers ---
    header_row1 = ["Part_Number"]
    header_row2 = [""]

    # P-file individual metrics headers
    col_idx = 2
    for p_key in all_p_keys:
        header_row1.extend([f"Foil {p_key}"] * len(P_INDIVIDUAL_KEYS))
        header_row2.extend(P_INDIVIDUAL_KEYS)
        if len(P_INDIVIDUAL_KEYS) > 1:
            ws.merge_cells(start_row=1, start_column=col_idx, end_row=1, end_column=col_idx + len(P_INDIVIDUAL_KEYS) - 1)
        col_idx += len(P_INDIVIDUAL_KEYS)

    # Aggregated component headers
    if sorted_component_keys:
        header_row1.extend(["Composants (Total)"] * len(sorted_component_keys))
        header_row2.extend(sorted_component_keys)
        if len(sorted_component_keys) > 1:
            ws.merge_cells(start_row=1, start_column=col_idx, end_row=1, end_column=col_idx + len(sorted_component_keys) - 1)
    
    ws.append(header_row1)
    ws.append(header_row2)

    # --- Style Headers ---
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
    for row in ws.iter_rows(min_row=1, max_row=2, max_col=ws.max_column):
        for cell in row:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

    # --- Add Data Rows ---
    for part_num in sorted(data_by_part.keys()):
        part_data = data_by_part[part_num]
        row_data = [part_num]

        # P-file individual metrics
        for p_key in all_p_keys:
            p_file_data = part_data.get(p_key, {})
            for individual_key in P_INDIVIDUAL_KEYS:
                row_data.append(p_file_data.get(individual_key, ""))
        
        # Aggregated component totals for this part_number
        for comp_key in sorted_component_keys:
            total_for_comp = 0
            for file_key, file_data in part_data.items():
                val = file_data.get(comp_key, 0)
                if isinstance(val, (int, float)):
                    total_for_comp += val
            row_data.append(total_for_comp if total_for_comp > 0 else "") # Only show if > 0

        ws.append(row_data)




    # --- Auto-adjust column widths ---
    for col in ws.columns:
        max_length = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except:
                pass
        ws.column_dimensions[col_letter].width = min(max_length + 2, 40)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
