from domain.layout import extract_column_section, find_sections_with_prefix
from domain.parsing import MONTHS
from infrastructure.sheets import read_all_months
from server import mcp

SECTION_PREFIXES = ("Despesas Fixas", "Despesas Variáveis", "Cartão de crédito - ", "Entradas - ")


def build_records(month: str, rows: list[list[str]]) -> list[dict]:
    records = []
    for row_idx, col_idx, title in find_sections_with_prefix(rows, SECTION_PREFIXES):
        for r_idx, cells in extract_column_section(rows, row_idx, col_idx, width=11):
            values = list(cells.values())
            if "Total" in values:
                continue
            records.append(
                {
                    "id": f"{month}:{r_idx}:{col_idx}",
                    "month": month,
                    "section": title,
                    "text": f"{month} | {title} | " + " | ".join(values),
                }
            )
    return records


@mcp.tool()
def export_records() -> dict:
    """
    Exports every expense/income/credit-card row of every month tab as flat text records.
    Used internally to build the semantic search index. Not meant for answering user questions.
    """
    records = []
    for month, rows in read_all_months(MONTHS).items():
        records += build_records(month, rows)
    return {"records": records}
