import os
import openpyxl
from openpyxl.utils import get_column_letter

def parse_excel_file(file_path):
    """
    Parses an Excel workbook with multi-sheet and merged header support.
    """
    wb = openpyxl.load_workbook(file_path, data_only=True)
    result = {
        "sheets": {},
        "total_sheets": len(wb.sheetnames),
        "total_rows": 0
    }
    
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        parsed_sheet = parse_worksheet(ws)
        result["sheets"][sheet_name] = parsed_sheet
        result["total_rows"] += len(parsed_sheet["rows"])
        
    return result

def parse_worksheet(ws):
    """
    Parses a single worksheet, unrolls merged header cells, and flattens column names.
    """
    max_row = ws.max_row
    max_col = ws.max_column
    
    if max_row < 1 or max_col < 1:
        return {"headers": [], "rows": [], "summary": "Empty worksheet"}

    # 1. Determine header depth using merged range boundaries and string analysis
    header_depth = 1
    
    # Check max_row of any merged cell starting in row 1 or 2
    for merged_range in ws.merged_cells.ranges:
        min_c, min_r, max_c, max_r = merged_range.bounds
        if min_r <= 2:
            header_depth = max(header_depth, max_r)

    # Inspect up to row 10 to see if row after header_depth is also a pure text header
    for r in range(header_depth, min(max_row, 10)):
        row_vals = [ws.cell(row=r, column=c).value for c in range(1, max_col + 1)]
        non_empty = [v for v in row_vals if v is not None]
        if not non_empty:
            continue
            
        # Check if current row consists predominantly of column labels
        # (strings that are not numeric data)
        string_count = sum(1 for v in non_empty if isinstance(v, str) and not v.replace('.', '', 1).isdigit())
        num_count = sum(1 for v in non_empty if isinstance(v, (int, float)))
        
        # If the row has numbers or looks like data (e.g. data records starting with string ID/Region),
        # header_depth ends right before this row!
        if r > 1 and num_count > 0:
            header_depth = r - 1
            break
        elif r > 1 and string_count == len(non_empty) and r == header_depth + 1:
            # Sub-header row with all text labels
            header_depth = r

    header_depth = max(1, min(header_depth, max_row))

    # 2. Build 2D grid for header rows
    grid = []
    for r in range(1, header_depth + 1):
        row_vals = [ws.cell(row=r, column=c).value for c in range(1, max_col + 1)]
        grid.append(row_vals)

    # 3. Unroll merged cells within header grid
    for merged_range in ws.merged_cells.ranges:
        min_c, min_r, max_c, max_r = merged_range.bounds
        if min_r <= header_depth:
            top_left_val = ws.cell(row=min_r, column=min_c).value
            for r in range(min_r, min(max_r + 1, header_depth + 1)):
                for c in range(min_c, max_c + 1):
                    grid[r - 1][c - 1] = top_left_val

    # 4. Construct composite column names
    final_headers = []
    for c in range(max_col):
        col_parts = []
        for r in range(header_depth):
            val = grid[r][c]
            if val is not None:
                val_str = str(val).strip()
                if val_str and (not col_parts or col_parts[-1] != val_str):
                    col_parts.append(val_str)
        
        if col_parts:
            header_name = " -> ".join(col_parts)
        else:
            header_name = f"Column_{get_column_letter(c+1)}"
            
        final_headers.append(header_name)

    # Disambiguate duplicate header names
    seen = {}
    unique_headers = []
    for h in final_headers:
        if h in seen:
            seen[h] += 1
            unique_headers.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 1
            unique_headers.append(h)

    # 5. Extract data rows
    data_rows = []
    start_data_row = header_depth + 1
    
    for r in range(start_data_row, max_row + 1):
        row_dict = {}
        has_val = False
        for c_idx, col_name in enumerate(unique_headers, start=1):
            val = ws.cell(row=r, column=c_idx).value
            if val is not None:
                has_val = True
                if hasattr(val, 'isoformat'):
                    val = val.isoformat()
                row_dict[col_name] = val
            else:
                row_dict[col_name] = None
                
        if has_val:
            row_dict["_row_number"] = r
            data_rows.append(row_dict)

    summary = (
        f"Sheet '{ws.title}' contains {len(data_rows)} rows and {len(unique_headers)} columns. "
        f"Headers: {', '.join(unique_headers[:6])}{'...' if len(unique_headers)>6 else ''}"
    )

    return {
        "headers": unique_headers,
        "rows": data_rows,
        "summary": summary
    }
