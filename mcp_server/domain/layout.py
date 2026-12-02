
Rows = list[list[str]]


def col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def cell_ref(row_idx: int, col_idx: int) -> str:
    return f"{col_letter(col_idx)}{row_idx + 1}"


def find_section(rows: Rows, title: str) -> tuple[int, int]:
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            if cell == title:
                return i, j
    return -1, -1


def find_sections_with_prefix(rows: Rows, prefixes: tuple[str, ...]) -> list[tuple[int, int, str]]:
    found = []
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            if cell.startswith(prefixes):
                found.append((i, j, cell))
    return found


def extract_column_section(rows: Rows, title_row: int, col: int, width: int = 4) -> list[tuple[int, dict[int, str]]]:
    result = []
    for row_idx in range(title_row + 1, len(rows)):
        row = rows[row_idx]
        cells = {c: row[c] for c in range(col, min(col + width, len(row))) if row[c]}
        if not cells:
            break
        result.append((row_idx, cells))
    return result
