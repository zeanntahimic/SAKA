"""Data Access Layer for table D24 usage_statistics: the daily totals (UC16).

One row per period ('this week', 'this month', 'this year', 'all time') and location
(location_filter = a psgc_code, or empty for all of Cebu). The daily run replaces them.
Counts are saved as they are; the "fewer than 5" rule is applied when they are shown.
"""

from data.supabase_client import get_client

TABLE = "usage_statistics"


def get(period: str, location_filter: str | None) -> dict | None:
    query = get_client().table(TABLE).select("*").eq("period", period)
    query = query.is_("location_filter", "null") if location_filter is None else query.eq("location_filter", location_filter)
    rows = query.order("updated_at", desc=True).limit(1).execute().data
    return rows[0] if rows else None


def replace(period: str, location_filter: str | None, row: dict) -> None:
    query = get_client().table(TABLE).delete().eq("period", period)
    query = query.is_("location_filter", "null") if location_filter is None else query.eq("location_filter", location_filter)
    query.execute()
    get_client().table(TABLE).insert({**row, "period": period, "location_filter": location_filter}).execute()
