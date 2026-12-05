"""Data Access Layer for app_config (fixed numbers such as the storm thresholds)."""

from data.supabase_client import get_client


def get_number(key: str) -> float | None:
    rows = get_client().table("app_config").select("value").eq("key", key).limit(1).execute().data
    return float(rows[0]["value"]) if rows and rows[0]["value"] is not None else None
