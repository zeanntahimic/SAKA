"""Data Access Layer for table D16 notification_settings."""

from data.supabase_client import get_client


def create_defaults(user_id: str) -> None:
    """Every notification type starts turned on (the table's defaults). Safe to call twice."""
    get_client().table("notification_settings").upsert({"user_id": user_id}, on_conflict="user_id").execute()
