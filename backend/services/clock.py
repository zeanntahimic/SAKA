"""Today's date in the Philippines (CLAUDE.md: everything in Asia/Manila)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from config import TIME_ZONE


def today() -> date:
    return datetime.now(ZoneInfo(TIME_ZONE)).date()
