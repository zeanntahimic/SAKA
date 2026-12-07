"""Data Access Layer for table D3 crops."""

from data.supabase_client import get_client


def get(crop_id: int) -> dict | None:
    rows = get_client().table("crops").select("*").eq("crop_id", crop_id).limit(1).execute().data
    return rows[0] if rows else None


def names() -> list[dict]:
    """Every crop's id, names and local names (hidden ones too), for the "Crop already exists." check
    and for Suggest a Crop (a suggested name may match any of them)."""
    return (
        get_client()
        .table("crops")
        .select("crop_id, name_english, name_filipino, name_cebuano, local_names, is_hidden")
        .execute()
        .data
    )


def add(crop: dict) -> dict:
    return get_client().table("crops").insert(crop).execute().data[0]


def update(crop_id: int, fields: dict) -> dict:
    """last_updated is set by a database trigger on every update."""
    return get_client().table("crops").update(fields).eq("crop_id", crop_id).execute().data[0]


def season_starts_in(month: int) -> list[dict]:
    """Visible crops whose planting season starts in this month (hidden crops get no season alert)."""
    return (
        get_client()
        .table("crops")
        .select("crop_id, name_english, name_cebuano")
        .eq("planting_season_start", month)
        .eq("is_hidden", False)
        .order("name_english")
        .execute()
        .data
    )
