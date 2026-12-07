"""Data Access Layer for table D14 planting_plans (AI planting plans, UC8).

plan_text holds the plan as JSON text ({"summary", "planting_date", "steps"}), so the app can show
the timeline of wireframe wf_06 without a new column. Deleting a crop removes its plans (on delete cascade).
"""

from data.supabase_client import get_client

COLUMNS = "plan_id, user_id, crop_id, plan_text, expected_harvest_date, forecast_date, created_at"
WITH_CROP = COLUMNS + ", crops(name_english, name_cebuano)"


def add(plan: dict) -> dict:
    return get_client().table("planting_plans").insert(plan).execute().data[0]


def get(plan_id: int) -> dict | None:
    rows = get_client().table("planting_plans").select(WITH_CROP).eq("plan_id", plan_id).limit(1).execute().data
    return rows[0] if rows else None


def for_user(user_id: str) -> list[dict]:
    """The user's saved plans, newest first."""
    return (
        get_client()
        .table("planting_plans")
        .select(WITH_CROP)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


def delete_for_crop(user_id: str, crop_id: int) -> None:
    """"Generate New Plan" replaces the old plan: the old one for this crop is removed first."""
    get_client().table("planting_plans").delete().eq("user_id", user_id).eq("crop_id", crop_id).execute()
