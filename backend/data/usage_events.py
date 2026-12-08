"""Data Access: the usage_events table (D23). Anonymous: it has no user id column."""

from datetime import date

from data.supabase_client import get_client


def add(event_type: str, crop_id: int | None, psgc_code: str | None, search_text: str | None) -> None:
    get_client().table("usage_events").insert(
        {"event_type": event_type, "crop_id": crop_id, "psgc_code": psgc_code, "search_text": search_text}
    ).execute()


PAGE = 1000  # Supabase returns at most 1000 rows per request, so read in pages


def since(start: date | None) -> list[dict]:
    """Every event from `start` (a date) until today; start=None = all time. For the daily totals (UC16)."""
    rows: list[dict] = []
    while True:
        query = get_client().table("usage_events").select("crop_id, psgc_code, event_type, search_text, event_date")
        if start is not None:
            query = query.gte("event_date", start.isoformat())
        page = query.order("event_id").range(len(rows), len(rows) + PAGE - 1).execute().data
        rows.extend(page)
        if len(page) < PAGE:
            return rows
