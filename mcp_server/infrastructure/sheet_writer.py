import re

from infrastructure.sheets import get_spreadsheet

DEFAULT_VALOR_COL = 9
PAID_COL = 2
DATE_COL = 4
DESCRIPTION_IDX = 6
EXPENSE_COLUMNS = 13
SUM_FORMULA = re.compile(r"=SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)")


def _find_total_row(rows: list, section_title: str) -> int:
    section_row = next((i for i, row in enumerate(rows) if section_title in row), -1)
    if section_row == -1:
        raise ValueError(f"Section '{section_title}' not found")
    for i in range(section_row + 1, len(rows)):
        if "Total" in rows[i]:
            return i + 1
    raise ValueError(f"Total row not found in section '{section_title}'")


def _find_valor_col(rows: list, section_title: str, total_row: int) -> int:
    for i, row in enumerate(rows):
        if section_title in row:
            for j in range(i + 1, total_row):
                if "Valor" in rows[j]:
                    return rows[j].index("Valor")
            break
    return DEFAULT_VALOR_COL


def _fix_sum_formula(sheet, total_row: int, col: int) -> None:
    formula = sheet.cell(total_row, col, value_render_option="FORMULA").value
    if formula and formula.startswith("=SUM"):
        new_formula = SUM_FORMULA.sub(
            lambda m: f"=SUM({m.group(1)}{m.group(2)}:{m.group(3)}{int(m.group(4)) + 1})", formula
        )
        sheet.update_cell(total_row, col, new_formula)


def _expand_pivot_table_sources(spreadsheet, sheet, inserted_row: int) -> None:
    result = spreadsheet.client.spreadsheets_get(
        spreadsheet.id,
        params={"fields": "sheets(properties.sheetId,data.rowData.values.pivotTable)"},
    )
    inserted_row_0 = inserted_row - 1
    requests = []

    for sheet_data in result.get("sheets", []):
        current_sheet_id = sheet_data.get("properties", {}).get("sheetId")
        for grid in sheet_data.get("data", []):
            for row_idx, row_data in enumerate(grid.get("rowData", [])):
                for col_idx, cell in enumerate(row_data.get("values", [])):
                    pivot = cell.get("pivotTable")
                    if not pivot:
                        continue
                    source = pivot.get("source", {})
                    start, end = source.get("startRowIndex", 0), source.get("endRowIndex", 0)
                    if source.get("sheetId") == sheet.id and start <= inserted_row_0 <= end:
                        pivot["source"]["endRowIndex"] = end + 1
                        requests.append(
                            {
                                "updateCells": {
                                    "rows": [{"values": [{"pivotTable": pivot}]}],
                                    "start": {"sheetId": current_sheet_id, "rowIndex": row_idx, "columnIndex": col_idx},
                                    "fields": "pivotTable",
                                }
                            }
                        )
    if requests:
        spreadsheet.batch_update({"requests": requests})


def _range(sheet_id: int, row: int, end_col: int, start_col: int = 0) -> dict:
    return {
        "sheetId": sheet_id,
        "startRowIndex": row,
        "endRowIndex": row + 1,
        "startColumnIndex": start_col,
        "endColumnIndex": end_col,
    }


def _copy_format_and_validation(sheet_id: int, source_row: int, dest_row: int, end_col: int) -> list[dict]:
    source, dest = _range(sheet_id, source_row, end_col), _range(sheet_id, dest_row, end_col)
    return [
        {"copyPaste": {"source": source, "destination": dest, "pasteType": paste_type, "pasteOrientation": "NORMAL"}}
        for paste_type in ("PASTE_FORMAT", "PASTE_DATA_VALIDATION")
    ]


def insert_row_before_total(sheet_name: str, section_title: str, row_data: list) -> int:
    spreadsheet = get_spreadsheet()
    sheet = spreadsheet.worksheet(sheet_name)
    total_row = _find_total_row(sheet.get_all_values(), section_title)

    sheet.insert_row(row_data, total_row, value_input_option="RAW")

    requests = _copy_format_and_validation(sheet.id, total_row - 2, total_row - 1, EXPENSE_COLUMNS)
    requests.append(
        {
            "setDataValidation": {
                "range": _range(sheet.id, total_row - 1, 2, start_col=1),
                "rule": {"condition": {"type": "BOOLEAN"}, "showCustomUi": True},
            }
        }
    )
    spreadsheet.batch_update({"requests": requests})

    _fix_sum_formula(sheet, total_row + 1, 12)
    _expand_pivot_table_sources(spreadsheet, sheet, total_row)
    return total_row


def insert_credit_card_row(sheet_name: str, section_title: str, row_data: list) -> int:
    spreadsheet = get_spreadsheet()
    sheet = spreadsheet.worksheet(sheet_name)
    rows = sheet.get_all_values()
    total_row = _find_total_row(rows, section_title)

    valor_col = _find_valor_col(rows, section_title, total_row) + 1
    row_data = list(row_data)
    value = float(row_data[9])
    row_data[9] = ""
    row_data.extend([""] * (valor_col + 1 - len(row_data)))
    row_data[valor_col] = value

    sheet.insert_row(row_data, total_row, value_input_option="RAW")

    end_col = max(valor_col + 2, 11)
    spreadsheet.batch_update({"requests": _copy_format_and_validation(sheet.id, total_row - 2, total_row - 1, end_col)})


    sheet.update_cell(total_row, valor_col + 1, value)
    _fix_sum_formula(sheet, total_row + 1, valor_col + 1)
    return total_row


def update_expense_payment(sheet_name: str, section_title: str, description: str, paid: bool, date: str | None = None) -> int:
    sheet = get_spreadsheet().worksheet(sheet_name)
    rows = sheet.get_all_values()

    section_row = next((i for i, row in enumerate(rows) if section_title in row), -1)
    if section_row == -1:
        raise ValueError(f"Section '{section_title}' not found")

    needle = description.lower()
    for i in range(section_row + 1, len(rows)):
        row = rows[i]
        if not any(row) or "Total" in row:
            break
        if len(row) > DESCRIPTION_IDX and needle in row[DESCRIPTION_IDX].lower():
            sheet.update_cell(i + 1, PAID_COL, paid)
            if date:
                sheet.update_cell(i + 1, DATE_COL, date)
            return i + 1

    raise ValueError(f"Expense '{description}' not found in section '{section_title}'")
