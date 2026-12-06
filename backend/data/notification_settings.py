"""Data Access Layer for table D16 notification_settings."""

from data.supabase_client import get_client


def create_defaults(user_id: str) -> None:
    """Every notification type starts turned on (the table's defaults). Safe to call twice."""
    get_client().table("notification_settings").upsert({"user_id": user_id}, on_conflict="user_id").execute()


def is_on(user_id: str, setting: str) -> bool:
    """Is this notification type turned on for the user? Missing row = the defaults (all on)."""
    rows = get_client().table("notification_settings").select(setting).eq("user_id", user_id).limit(1).execute().data
    return bool(rows[0][setting]) if rows else True


def save(user_id: str, fields: dict) -> None:
    """Turn notification types on or off (creates the row with the defaults if it is missing)."""
    get_client().table("notification_settings").upsert({"user_id": user_id, **fields}, on_conflict="user_id").execute()
