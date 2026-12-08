"""Data Access Layer for table D7 my_crops."""

from datetime import date

from data.supabase_client import get_client


def add(entry: dict) -> dict:
    return get_client().table("my_crops").insert(entry).execute().data[0]


def get(entry_id: int) -> dict | None:
    rows = get_client().table("my_crops").select("*").eq("entry_id", entry_id).limit(1).execute().data
    return rows[0] if rows else None


def update(entry_id: int, fields: dict) -> dict:
    return get_client().table("my_crops").update(fields).eq("entry_id", entry_id).execute().data[0]


def delete(entry_id: int) -> None:
    get_client().table("my_crops").delete().eq("entry_id", entry_id).execute()


def due_for_auto_clear(today: date) -> list[dict]:
    """Entries whose auto_clear_date has arrived, with the owner's city (for anonymous usage totals)."""
    return (
        get_client()
        .table("my_crops")
        .select("entry_id, user_id, crop_id, users(psgc_code), crops(name_english, name_cebuano)")
        .lte("auto_clear_date", today.isoformat())
        .execute()
        .data
    )


def harvest_on(day: date) -> list[dict]:
    """Entries whose estimated harvest date is `day`, with the crop's names."""
    return (
        get_client()
        .table("my_crops")
        .select("*, crops(name_english, name_cebuano)")
        .eq("estimated_harvest_date", day.isoformat())
        .execute()
        .data
    )


def for_crop(crop_id: int) -> list[dict]:
    """Every farmer's entries of one crop (their harvest dates change when days_to_harvest changes)."""
    return get_client().table("my_crops").select("*").eq("crop_id", crop_id).execute().data


def for_users(user_ids: list[str]) -> list[dict]:
    """The My Crops entries of these users, with the crop's names (storm alerts give advice per crop)."""
    if not user_ids:
        return []
    return (
        get_client()
        .table("my_crops")
        .select("entry_id, user_id, planting_date, estimated_harvest_date, crops(name_english, name_cebuano)")
        .in_("user_id", user_ids)
        .order("planting_date")
        .execute()
        .data
    )


def set_all_offline(user_id: str, available: bool) -> None:
    get_client().table("my_crops").update({"available_offline": available}).eq("user_id", user_id).execute()


def crop_places() -> list[dict]:
    """Every row's crop and its owner's city/municipality ({"crop_id", "psgc_code"}), no user ids:
    for the "now" counts in the usage statistics (UC16)."""
    rows: list[dict] = []
    while True:  # Supabase returns at most 1000 rows per request
        page = (
            get_client().table("my_crops").select("crop_id, users(psgc_code)")
            .order("entry_id").range(len(rows), len(rows) + 999).execute().data
        )
        rows.extend({"crop_id": row["crop_id"], "psgc_code": (row.get("users") or {}).get("psgc_code")} for row in page)
        if len(page) < 1000:
            return rows
