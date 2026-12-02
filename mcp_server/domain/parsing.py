import re
from datetime import date

MONTHS = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
BILLING_CUTOFF_DAY = 20

_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/\d{2,4})?$")
_TODAY_WORDS = {"hoje", "today"}


def parse_amount(raw: str) -> float:
    s = str(raw).replace("R$", "").replace("\u00a0", "").replace(" ", "").strip()
    if not s:
        raise ValueError("Empty amount")
    if "." in s and "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif "." in s:
        parts = s.split(".")
        if not (len(parts) == 2 and len(parts[1]) <= 2):
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"Invalid amount: {raw!r}") from None


def format_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def resolve_date(raw: str | None, today: date) -> str:
    if raw is None or not str(raw).strip() or str(raw).strip().lower() in _TODAY_WORDS:
        return today.strftime("%d/%m")
    text = str(raw).strip()
    if text.isdigit():
        day, month = int(text), today.month
    else:
        match = _DATE_RE.match(text)
        if not match:
            raise ValueError(f"Invalid date {raw!r}; use dd/mm")
        day, month = int(match.group(1)), int(match.group(2))
    if not (1 <= day <= 31 and 1 <= month <= 12):
        raise ValueError(f"Invalid date {raw!r}")
    return f"{day:02d}/{month:02d}"


def normalize_month(month: str) -> str:
    value = month.strip().upper()
    if value not in MONTHS:
        raise ValueError(f"Invalid month {month!r}; expected one of {', '.join(MONTHS)}")
    return value


def month_from_date(date_str: str) -> str:
    return MONTHS[int(date_str.split("/")[1]) - 1]


def first_billing_month_index(purchase_month: str, day: int) -> int:
    return MONTHS.index(purchase_month) + (1 if day <= BILLING_CUTOFF_DAY else 2)
