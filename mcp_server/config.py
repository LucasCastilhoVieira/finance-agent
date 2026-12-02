import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "America/Sao_Paulo"))


def today() -> date:
    return datetime.now(TIMEZONE).date()


def google_credentials_json() -> str:
    value = os.getenv("GOOGLE_CREDENTIALS")
    if not value:
        raise RuntimeError("GOOGLE_CREDENTIALS is not set")
    return value


def spreadsheet_id() -> str:
    value = os.getenv("SPREADSHEET_ID")
    if not value:
        raise RuntimeError("SPREADSHEET_ID is not set")
    return value


def sheet_year() -> int:
    return int(os.getenv("SHEET_YEAR", today().year))


def people() -> set[str]:
    return {name.strip() for name in os.getenv("PEOPLE", "").split(",") if name.strip()}
