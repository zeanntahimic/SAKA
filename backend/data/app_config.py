"""Data Access Layer for app_config (fixed numbers such as the storm thresholds)."""

from data.supabase_client import get_client


def get_number(key: str) -> float | None:
    rows = get_client().table("app_config").select("value").eq("key", key).limit(1).execute().data
    return float(rows[0]["value"]) if rows and rows[0]["value"] is not None else None


def get_numbers(keys: list[str]) -> dict[str, float | None]:
    """Several values in one call: {key: value} (None = not decided yet)."""
    rows = get_client().table("app_config").select("key, value").in_("key", keys).execute().data
    found = {row["key"]: (float(row["value"]) if row["value"] is not None else None) for row in rows}
    return {key: found.get(key) for key in keys}
