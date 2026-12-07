"""Data Access: the usage_events table (D23). Anonymous: it has no user id column."""

from data.supabase_client import get_client


def add(event_type: str, crop_id: int | None, psgc_code: str | None, search_text: str | None) -> None:
    get_client().table("usage_events").insert(
        {"event_type": event_type, "crop_id": crop_id, "psgc_code": psgc_code, "search_text": search_text}
    ).execute()
