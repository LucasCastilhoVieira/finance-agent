import config
from domain.layout import cell_ref, extract_column_section, find_section
from domain.parsing import format_brl, normalize_month, parse_amount
from infrastructure.sheets import read_sheet
from server import mcp

SUMMARY_LABELS = {"Receitas", "Saídas", "Saldo Atual", "Saldo Final"}
EXPENSE_SECTIONS = ("Despesas Fixas", "Despesas Variáveis")


def _first_money_after(row: list[str], index: int) -> str | None:
    return next((cell for cell in row[index + 1 :] if cell and cell.startswith("R$")), None)


def _section_cells(rows: list, title: str, width: int) -> list[dict]:
    row_idx, col_idx = find_section(rows, title)
    if row_idx == -1:
        return []
    result = [{"loc": cell_ref(row_idx, col_idx), "value": title}]
    for r_idx, cells in extract_column_section(rows, row_idx, col_idx, width):
        result += [{"loc": cell_ref(r_idx, c_idx), "value": value} for c_idx, value in cells.items()]
    return result


@mcp.tool()
def get_summary(month: str) -> dict:
    """
    Returns the financial summary for a given month: Receitas, Saídas, individual balances per person, Saldo Atual, Saldo Final.
    Use this for questions about overall income, total expenses, balances, or how much someone has left.

    Args:
        month: Sheet tab name (e.g. "JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ").
    """
    rows = read_sheet(normalize_month(month))
    people = config.people()
    summary = {}
    for row in rows:
        for i, cell in enumerate(row):
            if cell in SUMMARY_LABELS or cell in people:
                value = _first_money_after(row, i)
                if value:
                    summary[cell] = value
    return summary


@mcp.tool()
def get_user_balance(month: str, user: str) -> dict:
    """
    Returns how much a specific person has remaining (saldo disponível) in a given month.
    Use this when the user asks "quanto a pessoa tem sobrando", "quanto sobra pra fulano",
    "saldo do fulano", "quanto ainda tenho", etc.

    Args:
        month: Sheet tab name (e.g. "JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ").
        user: The person's name as it appears in the spreadsheet.
    """
    month = normalize_month(month)
    for row in read_sheet(month):
        for i, cell in enumerate(row):
            if cell == user:
                value = _first_money_after(row, i)
                if value:
                    return {"user": user, "month": month, "balance": value}
    return {"user": user, "month": month, "balance": "Não encontrado"}


@mcp.tool()
def get_income(month: str, user: str) -> list:
    """
    Returns the income entries (Entradas) for a specific user in a given month.
    Use this for questions about how much a person received or earned.

    Args:
        month: Sheet tab name (e.g. "JUL").
        user: The person's name as it appears in the spreadsheet.
    """
    return _section_cells(read_sheet(normalize_month(month)), f"Entradas - {user}", width=4)


@mcp.tool()
def get_expenses(month: str, user: str = None, paid: bool = None) -> list:
    """
    Returns fixed and variable expenses for a given month, optionally filtered by user and/or payment status.

    Args:
        month: Sheet tab name (e.g. "JUL").
        user: Optional. Filter by person name.
        paid: Optional. Use paid=true to return only paid expenses, paid=false to return only pending/unpaid expenses.
              When the user asks "what is missing to pay", "what hasn't been paid", or "pending expenses", always pass paid=false.
              When the user asks "what was paid", always pass paid=true.
              If not specified, returns all expenses regardless of payment status.
    """
    rows = read_sheet(normalize_month(month))
    filtered = user is not None or paid is not None
    result = []

    for section_title in EXPENSE_SECTIONS:
        row_idx, col_idx = find_section(rows, section_title)
        if row_idx == -1:
            continue
        result.append({"loc": cell_ref(row_idx, col_idx), "value": section_title})

        section = extract_column_section(rows, row_idx, col_idx, width=11)
        total_value = 0.0
        for r_idx, cells in section:
            if "Total" in cells.values():
                continue
            row = rows[r_idx]
            paid_flag = row[1] if len(row) > 1 else ""
            paid_by = row[2] if len(row) > 2 else ""
            if user and paid_by != user:
                continue
            if paid is not None and (paid_flag == "TRUE") != paid:
                continue
            for c_idx, value in cells.items():
                if value.startswith("R$"):
                    try:
                        total_value += parse_amount(value)
                    except ValueError:
                        pass
                result.append({"loc": cell_ref(r_idx, c_idx), "value": value})

        if filtered:
            result.append({"value": f"Total ({user or 'filtrado'})", "total": format_brl(total_value)})
        else:
            for r_idx, cells in section:
                if "Total" in cells.values():
                    result += [{"loc": cell_ref(r_idx, c), "value": v} for c, v in cells.items()]
                    break
    return result


@mcp.tool()
def compare_months(month_1: str, month_2: str, section: str = "summary") -> dict:
    """
    Compares financial data between two months.

    Args:
        month_1: First month (e.g. "JUN").
        month_2: Second month (e.g. "JUL").
        section: What to compare — "summary", "expenses", or "income". Defaults to "summary".
    """

    def collect(month: str):
        if section == "expenses":
            return get_expenses(month)
        if section == "income":
            rows = read_sheet(normalize_month(month))
            prefix = "Entradas - "
            titles = [cell for row in rows[:3] for cell in row if cell.startswith(prefix)]
            return {t: get_income(month, t.removeprefix(prefix)) for t in titles}
        return get_summary(month)

    return {month_1: collect(month_1), month_2: collect(month_2)}


@mcp.tool()
def get_credit_card_expenses(month: str, user: str) -> list:
    """
    Returns the credit card expenses for a specific user in a given month.
    Use this when the user asks to see credit card bills, installments, or what's on the card.

    Args:
        month: Sheet tab name (e.g. "JUL", "AGO").
        user: Card owner name as it appears in the spreadsheet.
    """
    return _section_cells(read_sheet(normalize_month(month)), f"Cartão de crédito - {user}", width=10)
