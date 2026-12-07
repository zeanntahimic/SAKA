"""Data Access Layer for table D4 crop_suggestions.

One row per farmer per suggested crop. Rows with the same crop name (any letter case) are shown to
admins as one request ("Suggested by N farmers", wireframe wf_12).
"""

from data.supabase_client import get_client


def add(row: dict) -> dict:
    return get_client().table("crop_suggestions").insert(row).execute().data[0]


def all_rows() -> list[dict]:
    """Every suggestion, oldest first (admins group them by crop name)."""
    return get_client().table("crop_suggestions").select("*").order("submitted_at").execute().data


def get_many(suggestion_ids: list[int]) -> list[dict]:
    if not suggestion_ids:
        return []
    return get_client().table("crop_suggestions").select("*").in_("suggestion_id", suggestion_ids).execute().data


def update_many(suggestion_ids: list[int], fields: dict) -> None:
    if suggestion_ids:
        get_client().table("crop_suggestions").update(fields).in_("suggestion_id", suggestion_ids).execute()


def get(suggestion_id: int) -> dict | None:
    rows = get_client().table("crop_suggestions").select("*").eq("suggestion_id", suggestion_id).limit(1).execute().data
    return rows[0] if rows else None


def delete(suggestion_id: int) -> None:
    get_client().table("crop_suggestions").delete().eq("suggestion_id", suggestion_id).execute()
