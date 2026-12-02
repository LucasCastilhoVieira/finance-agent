import json

import gspread

import config


def get_spreadsheet() -> gspread.Spreadsheet:
    credentials = json.loads(config.google_credentials_json())
    client = gspread.service_account_from_dict(credentials)
    return client.open_by_key(config.spreadsheet_id())


def read_sheet(sheet_name: str) -> list[list[str]]:
    return get_spreadsheet().worksheet(sheet_name).get_all_values()


def read_all_months(month_names: list[str]) -> dict[str, list[list[str]]]:
    spreadsheet = get_spreadsheet()
    existing = {ws.title: ws for ws in spreadsheet.worksheets()}
    return {name: existing[name].get_all_values() for name in month_names if name in existing}
