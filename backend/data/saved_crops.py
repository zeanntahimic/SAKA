"""Data Access Layer for table D6 saved_crops (the app saves and unsaves directly; the backend changes offline access)."""

from data.supabase_client import get_client


def get(saved_id: int) -> dict | None:
    rows = get_client().table("saved_crops").select("*").eq("saved_id", saved_id).limit(1).execute().data
    return rows[0] if rows else None


def set_available_offline(saved_id: int, available: bool) -> None:
    get_client().table("saved_crops").update({"available_offline": available}).eq("saved_id", saved_id).execute()


def set_all_offline(user_id: str, available: bool) -> None:
    get_client().table("saved_crops").update({"available_offline": available}).eq("user_id", user_id).execute()


def crop_places() -> list[dict]:
    """Every row's crop and its owner's city/municipality ({"crop_id", "psgc_code"}), no user ids:
    for the "now" counts in the usage statistics (UC16)."""
    rows: list[dict] = []
    while True:  # Supabase returns at most 1000 rows per request
        page = (
            get_client().table("saved_crops").select("crop_id, users(psgc_code)")
            .order("saved_id").range(len(rows), len(rows) + 999).execute().data
        )
        rows.extend({"crop_id": row["crop_id"], "psgc_code": (row.get("users") or {}).get("psgc_code")} for row in page)
        if len(page) < 1000:
            return rows
