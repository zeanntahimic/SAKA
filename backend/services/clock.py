"""Today's date and the time now in the Philippines (CLAUDE.md: everything in Asia/Manila)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from config import TIME_ZONE

MANILA = ZoneInfo(TIME_ZONE)


def now() -> datetime:
    return datetime.now(MANILA)


def today() -> date:
    return now().date()
