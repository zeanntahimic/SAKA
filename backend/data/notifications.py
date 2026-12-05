"""Data Access Layer for table D15 notifications."""

from data.supabase_client import get_client


def add(notification: dict) -> dict:
    return get_client().table("notifications").insert(notification).execute().data[0]


def exists(user_id: str, notification_type: str, source_type: str, source_id: int, sent_after: str) -> bool:
    """Was this notification already made (so a job that runs twice does not send it twice)?"""
    rows = (
        get_client()
        .table("notifications")
        .select("notification_id")
        .eq("user_id", user_id)
        .eq("notification_type", notification_type)
        .eq("source_type", source_type)
        .eq("source_id", source_id)
        .gte("send_time", sent_after)
        .limit(1)
        .execute()
        .data
    )
    return bool(rows)
