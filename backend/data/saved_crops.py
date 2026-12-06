"""Data Access Layer for table D6 saved_crops (the app saves and unsaves directly; the backend changes offline access)."""

from data.supabase_client import get_client


def get(saved_id: int) -> dict | None:
    rows = get_client().table("saved_crops").select("*").eq("saved_id", saved_id).limit(1).execute().data
    return rows[0] if rows else None


def set_available_offline(saved_id: int, available: bool) -> None:
    get_client().table("saved_crops").update({"available_offline": available}).eq("saved_id", saved_id).execute()


def set_all_offline(user_id: str, available: bool) -> None:
    get_client().table("saved_crops").update({"available_offline": available}).eq("user_id", user_id).execute()
