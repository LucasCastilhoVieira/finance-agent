import config
from domain.parsing import (
    MONTHS,
    first_billing_month_index,
    month_from_date,
    normalize_month,
    parse_amount,
    resolve_date,
)
from infrastructure.sheet_writer import insert_credit_card_row, insert_row_before_total, update_expense_payment
from server import mcp

EXPENSE_TYPES = ("Despesas Fixas", "Despesas Variáveis")


def _check_expense_type(expense_type: str) -> str:
    if expense_type not in EXPENSE_TYPES:
        raise ValueError(f"expense_type must be one of {EXPENSE_TYPES}")
    return expense_type


@mcp.tool()
def add_expense(
    month: str,
    expense_type: str,
    paid: bool,
    user: str,
    category: str,
    description: str,
    payment_method: str,
    amount: str,
    date: str = None,
) -> dict:
    """
    Inserts a new expense row into the spreadsheet before the Total row of the given section.

    Args:
        month: Sheet tab name (e.g. "JUL").
        expense_type: "Despesas Fixas" or "Despesas Variáveis".
        paid: Whether the expense has been paid (True/False).
        user: Who owns the expense, as named in the spreadsheet.
        category: Expense category (e.g. "Alimentação", "Transporte").
        description: Expense description (e.g. "Almoço", "Uber").
        payment_method: Payment method (e.g. "Pix", "Dinheiro", "Débito").
        amount: The monetary value as a STRING, exactly as the user typed it in Brazilian format.
                Examples: "12,00", "R$ 1.200,50", "150", "89,90". Do NOT convert to float yourself.
        date: Payment date in dd/mm format. If not provided or user says "hoje", uses today. If only a day number is given (e.g. "5"), uses that day with current month.
    """
    month = normalize_month(month)
    section = _check_expense_type(expense_type)
    date = resolve_date(date, config.today())
    row = [
        "",
        bool(paid),
        user,
        date,
        category,
        "",
        description,
        "",
        payment_method,
        "",
        "",
        parse_amount(amount),
    ]
    return {"inserted_at_row": insert_row_before_total(month, section, row), "data": row}


@mcp.tool()
def add_credit_card_expense(
    user: str,
    category: str,
    description: str,
    installments: int,
    installment_amount: str,
    purchase_date: str = None,
    purchase_month: str = None,
) -> dict:
    """
    Inserts a credit card purchase into the spreadsheet across all installment months.
    Applies the billing cutoff rule: purchases on day <= 20 appear on next month's bill,
    purchases after day 20 appear two months ahead.

    Args:
        user: Card owner, as named in the spreadsheet.
        category: Expense category (e.g. "Alimentação", "Lazer").
        description: Purchase description (e.g. "Amazon", "iFood").
        installments: Number of installments (1 for single payment, e.g. 3 for 3x).
        installment_amount: The value PER INSTALLMENT as a STRING in Brazilian format.
                            Examples: "12,00", "R$ 150,00", "89,90". Do NOT convert to float yourself.
        purchase_date: Purchase date in dd/mm format. If not provided or user says "hoje", uses today. If only a day is given, uses current month.
        purchase_month: Month the purchase was made (e.g. "JUL"). If not provided, inferred from purchase_date.
    """
    if installments < 1:
        raise ValueError("installments must be >= 1")
    purchase_date = resolve_date(purchase_date, config.today())
    purchase_month = normalize_month(purchase_month) if purchase_month else month_from_date(purchase_date)
    amount = parse_amount(installment_amount)

    day = int(purchase_date.split("/")[0])
    first = first_billing_month_index(purchase_month, day)
    if first + installments > len(MONTHS):
        raise ValueError(
            f"{installments}x starting in {MONTHS[first % 12]} runs past DEZ. "
            "The spreadsheet only covers one year; nothing was inserted."
        )

    purchase_month_number = MONTHS.index(purchase_month) + 1
    full_date = f"{day:02d}/{purchase_month_number:02d}/{config.sheet_year()}"
    section_title = f"Cartão de crédito - {user}"

    inserted = []
    for i in range(installments):
        target_month = MONTHS[first + i]
        label = f"{i + 1}/{installments}" if installments > 1 else "-"
        row = ["", "", full_date, category, "", description, "", "", label, amount, ""]
        insert_credit_card_row(target_month, section_title, row)
        inserted.append({"month": target_month, "installment": label})
    return {"inserted": inserted}


@mcp.tool()
def update_payment_status(
    month: str,
    expense_type: str,
    description: str,
    paid: bool,
    date: str = None,
) -> dict:
    """
    Marks an expense as paid or unpaid and optionally updates the payment date.

    Args:
        month: Sheet tab name (e.g. "JUL").
        expense_type: "Despesas Fixas" or "Despesas Variáveis".
        description: Part of the expense description to search for (e.g. "Combustivel", "Netflix").
        paid: True to mark as paid, False to mark as unpaid.
        date: Payment date in dd/mm format.
              - If user says "hoje" or doesn't mention a date, use today's date.
              - If user says only a day number (e.g. "dia 5"), use that day with the current month.
              - If user provides full date (e.g. "07/08"), use it as-is.
    """
    date = resolve_date(date, config.today())
    row = update_expense_payment(normalize_month(month), _check_expense_type(expense_type), description, paid, date)
    return {"updated_row": row, "paid": paid, "date": date}
