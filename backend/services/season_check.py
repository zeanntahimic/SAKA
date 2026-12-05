"""Infrastructure Services: Season Check Service (UC17, Lucid "Season period" states).

Makes the season periods (rainy, dry, cool/Amihan) from the usual season months built into the app
(table season_months; Cebu: rainy June-November, dry December-May, cool December-February).
Run once a day by the 6:00 AM job. It keeps periods for last year, this year and next year, so the
Crop Calendar can show the months around today. A season that wraps the year (dry: December to May)
starts in one year and ends in the next.

Whether a period is Upcoming ("Expected"), Active or Ended is worked out from today's date
when it is shown, so nothing has to be updated when a season starts or ends.
"""

import calendar
from datetime import date

from data import season_periods


def period(start_year: int, start_month: int, end_month: int) -> tuple[date, date]:
    """First day of the start month to the last day of the end month (next year if it wraps)."""
    end_year = start_year if end_month >= start_month else start_year + 1
    last_day = calendar.monthrange(end_year, end_month)[1]
    return date(start_year, start_month, 1), date(end_year, end_month, last_day)


def periods_for(row: dict, years: list[int]) -> list[dict]:
    result = []
    for year in years:
        start, end = period(year, int(row["start_month"]), int(row["end_month"]))
        result.append(
            {"province": row["province"], "season_type": row["season_type"], "start_date": start.isoformat(), "end_date": end.isoformat()}
        )
    return result


def missing_periods(rows: list[dict], existing: dict[str, set[tuple[str, str]]], today: date) -> list[dict]:
    """The periods for last year, this year and next year that are not saved yet."""
    years = [today.year - 1, today.year, today.year + 1]
    wanted = []
    for row in rows:
        saved = existing.get(row["province"], set())
        wanted += [p for p in periods_for(row, years) if (p["season_type"], p["start_date"]) not in saved]
    return wanted


def update_season_periods(today: date) -> int:
    """Save the periods that are missing. Returns how many were added."""
    rows = season_periods.usual_months()
    existing = {
        province: {(p["season_type"], p["start_date"]) for p in season_periods.existing(province)}
        for province in {row["province"] for row in rows}
    }
    new = missing_periods(rows, existing, today)
    season_periods.add_many(new)
    return len(new)
