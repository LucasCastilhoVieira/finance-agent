from datetime import date

import pytest

from domain.layout import col_letter, extract_column_section
from domain.parsing import (
    first_billing_month_index,
    format_brl,
    month_from_date,
    normalize_month,
    parse_amount,
    resolve_date,
)
from tools.export import build_records


@pytest.mark.parametrize(
    "raw,expected",
    [("R$ 1.200,50", 1200.5), ("12,00", 12.0), ("12.00", 12.0), ("1.200", 1200.0), ("R$12", 12.0), ("1200", 1200.0), ("89,9", 89.9), ("1.5", 1.5)],
)
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected


@pytest.mark.parametrize("raw", ["", "abc", "R$"])
def test_parse_amount_invalid(raw):
    with pytest.raises(ValueError):
        parse_amount(raw)


def test_format_brl():
    assert format_brl(1234.5) == "R$ 1.234,50"


TODAY = date(2026, 7, 15)


@pytest.mark.parametrize(
    "raw,expected",
    [(None, "15/07"), ("hoje", "15/07"), ("5", "05/07"), ("7/8", "07/08"), ("07/08/2026", "07/08")],
)
def test_resolve_date(raw, expected):
    assert resolve_date(raw, TODAY) == expected


@pytest.mark.parametrize("raw", ["32", "10/13", "ontem"])
def test_resolve_date_invalid(raw):
    with pytest.raises(ValueError):
        resolve_date(raw, TODAY)


def test_months_and_billing_cutoff():
    assert normalize_month(" jul ") == "JUL"
    with pytest.raises(ValueError):
        normalize_month("JULHO")
    assert month_from_date("05/08") == "AGO"
    assert first_billing_month_index("JUL", 20) == MONTHS_IDX["AGO"]
    assert first_billing_month_index("JUL", 21) == MONTHS_IDX["SET"]


MONTHS_IDX = {"AGO": 7, "SET": 8}


def test_col_letter():
    assert [col_letter(i) for i in (0, 25, 26, 27, 51, 52)] == ["A", "Z", "AA", "AB", "AZ", "BA"]


def test_extract_and_export_records():
    rows = [
        ["Despesas Fixas", "", ""],
        ["", "TRUE", "Ana", "Netflix", "R$ 40,00"],
        ["", "FALSE", "Bia", "Aluguel", "R$ 1.000,00"],
        ["Total", "", "", "", "R$ 1.040,00"],
        ["", "", ""],
        ["Despesas Variáveis"],
    ]
    section = extract_column_section(rows, 0, 0, width=11)
    assert len(section) == 3
    records = build_records("JUL", rows)
    texts = [r["text"] for r in records]
    assert any("Netflix" in t for t in texts)
    assert not any("Total" in t for t in texts)
    assert len({r["id"] for r in records}) == len(records)
