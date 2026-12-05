"""Data Access Layer for table D3 crops."""

from data.supabase_client import get_client


def get(crop_id: int) -> dict | None:
    rows = get_client().table("crops").select("*").eq("crop_id", crop_id).limit(1).execute().data
    return rows[0] if rows else None
