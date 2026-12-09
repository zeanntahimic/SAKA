"""Data Access Layer for table D20 sms_subscriptions.

At sign-up, "Send me SMS alerts" creates a *pending* subscription (is_active = false,
subscribed_at = empty). It becomes active when the phone number is verified, with all three
alert types on and no second code (CLAUDE.md section 5). Later the user can subscribe the account
number or unsubscribe in Settings > SMS Alerts (business/sms_alerts.py).
language ('en'/'ceb') and psgc_code follow the account (added 8 Dec 2026).
Another number (added 9 Dec 2026, UC10): a row waiting for its code has is_active = false,
subscribed_at = empty and code_sent_at set; verify_code holds the code's hash (never the code),
wrong_code_tries / locked_until the same limits as every code. One such row per user.
"""

from datetime import datetime, timezone

from data.supabase_client import get_client

TABLE = "sms_subscriptions"
SMS_TYPES = ("weather_alerts", "planting_season_updates", "harvest_reminders")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def replace_pending(user_id: str, phone_number: str | None, language: str = "en", psgc_code: str | None = None) -> None:
    """Remove an unfinished sign-up's pending subscription, then add a new one if asked."""
    client = get_client()
    client.table(TABLE).delete().eq("user_id", user_id).eq("is_active", False).is_("subscribed_at", "null").execute()
    if phone_number:
        client.table(TABLE).insert(
            {"user_id": user_id, "phone_number": phone_number, "is_active": False, "language": language, "psgc_code": psgc_code}
        ).execute()


def activate_pending(user_id: str) -> None:
    (
        get_client()
        .table(TABLE)
        .update({"is_active": True, "subscribed_at": _now(), "updated_at": _now()})
        .eq("user_id", user_id)
        .eq("is_active", False)
        .is_("subscribed_at", "null")
        .is_("code_sent_at", "null")  # never a number still waiting for its own code
        .execute()
    )


def latest_for_user(user_id: str) -> dict | None:
    """The user's subscription (the active one, else the newest)."""
    rows = (
        get_client()
        .table(TABLE)
        .select("*")
        .eq("user_id", user_id)
        .order("is_active", desc=True)
        .order("subscription_id", desc=True)
        .limit(1)
        .execute()
        .data
    )
    return rows[0] if rows else None


def active_for_phone(phone_number: str) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("phone_number", phone_number).eq("is_active", True).limit(1).execute().data
    return rows[0] if rows else None


def subscribe(user_id: str, phone_number: str, language: str, psgc_code: str | None) -> dict:
    """Turn the user's subscription on (all three types), or make one."""
    now = _now()
    fields = {
        "phone_number": phone_number,
        "is_active": True,
        "language": language,
        "psgc_code": psgc_code,
        "subscribed_at": now,
        "updated_at": now,
        **{sms_type: True for sms_type in SMS_TYPES},
    }
    current = latest_for_user(user_id)
    client = get_client()
    if current:
        return client.table(TABLE).update(fields).eq("subscription_id", current["subscription_id"]).execute().data[0]
    return client.table(TABLE).insert({"user_id": user_id, **fields}).execute().data[0]


def unsubscribe(user_id: str) -> None:
    get_client().table(TABLE).update({"is_active": False, "updated_at": _now()}).eq("user_id", user_id).eq("is_active", True).execute()


def follow_account(user_id: str, fields: dict) -> None:
    """The account's language or location changed: the user's subscriptions follow."""
    if fields:
        get_client().table(TABLE).update({**fields, "updated_at": _now()}).eq("user_id", user_id).execute()


def active_for_users(user_ids: list[str], sms_type: str, test_only: bool = False) -> dict[str, dict]:
    """Active subscriptions of these users that chose this SMS type, by user id. Inactive ones never get texts.
    test_only (demo mode): only subscriptions marked is_test."""
    if not user_ids or sms_type not in SMS_TYPES:
        return {}
    query = get_client().table(TABLE).select("*").in_("user_id", user_ids).eq("is_active", True).eq(sms_type, True)
    if test_only:
        query = query.eq("is_test", True)
    return {row["user_id"]: row for row in query.execute().data}


def test_user_ids() -> list[str]:
    """Demo mode: the users whose SMS subscription is marked is_test (set by the team in the SQL Editor)."""
    rows = get_client().table(TABLE).select("user_id").eq("is_test", True).not_.is_("user_id", "null").execute().data
    return sorted({row["user_id"] for row in rows})


def active_count_by_location() -> dict[str, int]:
    """How many active SMS subscriptions each location (psgc_code) has. Totals only, for statistics (UC16)."""
    counts: dict[str, int] = {}
    done = 0
    while True:
        page = (
            get_client().table(TABLE).select("psgc_code").eq("is_active", True)
            .order("subscription_id").range(done, done + 999).execute().data
        )
        for row in page:
            if row["psgc_code"]:
                counts[row["psgc_code"]] = counts.get(row["psgc_code"], 0) + 1
        done += len(page)
        if len(page) < 1000:
            return counts


def update(subscription_id: int, fields: dict) -> dict:
    return (
        get_client().table(TABLE).update({**fields, "updated_at": _now()})
        .eq("subscription_id", subscription_id).execute().data[0]
    )


def waiting_for_code(user_id: str) -> dict | None:
    """The user's other number that still waits for its verification code."""
    rows = (
        get_client().table(TABLE).select("*").eq("user_id", user_id).eq("is_active", False)
        .is_("subscribed_at", "null").not_.is_("code_sent_at", "null")
        .order("subscription_id", desc=True).limit(1).execute().data
    )
    return rows[0] if rows else None


def add(fields: dict) -> dict:
    return get_client().table(TABLE).insert({**fields, "updated_at": _now()}).execute().data[0]
