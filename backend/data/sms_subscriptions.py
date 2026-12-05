"""Data Access Layer for table D20 sms_subscriptions.

At sign-up, "Send me SMS alerts" creates a *pending* subscription (is_active = false,
subscribed_at = empty). It becomes active when the phone number is verified, with all three
alert types on and no second code (CLAUDE.md section 5).
"""

from datetime import datetime, timezone

from data.supabase_client import get_client


def replace_pending(user_id: str, phone_number: str | None) -> None:
    """Remove an unfinished sign-up's pending subscription, then add a new one if asked."""
    client = get_client()
    (
        client.table("sms_subscriptions")
        .delete()
        .eq("user_id", user_id)
        .eq("is_active", False)
        .is_("subscribed_at", "null")
        .execute()
    )
    if phone_number:
        client.table("sms_subscriptions").insert(
            {"user_id": user_id, "phone_number": phone_number, "is_active": False}
        ).execute()


def activate_pending(user_id: str) -> None:
    (
        get_client()
        .table("sms_subscriptions")
        .update({"is_active": True, "subscribed_at": datetime.now(timezone.utc).isoformat()})
        .eq("user_id", user_id)
        .eq("is_active", False)
        .is_("subscribed_at", "null")
        .execute()
    )
