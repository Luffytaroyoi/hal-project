import os
import openpyxl
from openpyxl.styles import Alignment, Font
from chatbot.services.excel_parser import parse_excel_file

def create_sample_excel():
    wb = openpyxl.Workbook()
    
    # Sheet 1: Financials with Merged Headers
    ws1 = wb.active
    ws1.title = "Financial_2024"
    
    # Row 1: Merged headers across columns
    ws1.merge_cells("A1:A2") # Region
    ws1["A1"] = "Region"
    
    ws1.merge_cells("B1:C1") # Revenue
    ws1["B1"] = "Revenue ($)"
    ws1["B2"] = "Q1"
    ws1["C2"] = "Q2"
    
    ws1.merge_cells("D1:E1") # Expenses
    ws1["D1"] = "Expenses ($)"
    ws1["D2"] = "Q1"
    ws1["E2"] = "Q2"
    
    # Data rows for Sheet 1
    data1 = [
        ["North", 150000, 180000, 90000, 95000],
        ["South", 120000, 135000, 70000, 72000],
        ["East",  200000, 220000, 110000, 115000],
        ["West",  175000, 190000, 98000, 102000],
    ]
    for row in data1:
        ws1.append(row)
        
    # Sheet 2: Inventory
    ws2 = wb.create_sheet(title="Product_Inventory")
    
    ws2.merge_cells("A1:B1")
    ws2["A1"] = "Product Overview"
    ws2["A2"] = "Product ID"
    ws2["B2"] = "Product Name"
    
    ws2.merge_cells("C1:D1")
    ws2["C1"] = "Stock Metrics"
    ws2["C2"] = "Units in Stock"
    ws2["D2"] = "Reorder Level"
    
    data2 = [
        ["PROD-001", "Laptop Pro 15", 45, 10],
        ["PROD-002", "Wireless Mouse", 120, 25],
        ["PROD-003", "4K Monitor 27", 30, 5],
        ["PROD-004", "Mechanical Keyboard", 85, 15],
    ]
    for row in data2:
        ws2.append(row)
        
    file_path = "sample_merged_headers.xlsx"
    wb.save(file_path)
    print(f"Created sample excel file: {file_path}")
    return file_path

if __name__ == "__main__":
    path = create_sample_excel()
    parsed = parse_excel_file(path)
    print("\n--- PARSED EXCEL RESULTS ---")
    print(f"Total Sheets: {parsed['total_sheets']}")
    for sheet_name, sheet_data in parsed["sheets"].items():
        print(f"\nSheet Name: {sheet_name}")
        print(f"Headers: {sheet_data['headers']}")
        print(f"Sample Row 1: {sheet_data['rows'][0]}")
