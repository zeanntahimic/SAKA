"""Data Access Layer for table D21 sms_messages (one row per text; see services/sms.py for the states)."""

from data.supabase_client import get_client

TABLE = "sms_messages"


def add(row: dict) -> dict:
    return get_client().table(TABLE).insert(row).execute().data[0]


def update(sms_id: int, fields: dict) -> dict:
    return get_client().table(TABLE).update(fields).eq("sms_id", sms_id).execute().data[0]


def get(sms_id: int) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("sms_id", sms_id).limit(1).execute().data
    return rows[0] if rows else None


def find_by_gateway_id(gateway_message_id: str) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("gateway_message_id", gateway_message_id).limit(1).execute().data
    return rows[0] if rows else None


def due_for_retry(now_iso: str) -> list[dict]:
    """Failed texts whose next 30-minute try is due."""
    return (
        get_client().table(TABLE).select("*").eq("status", "failed").lte("next_try_at", now_iso).order("sms_id").execute().data
    )


def waiting_for_state(since_iso: str) -> list[dict]:
    """Texts the gateway took (pending or sent) since `since_iso`: their state is asked again."""
    return (
        get_client()
        .table(TABLE)
        .select("*")
        .in_("status", ["pending", "sent"])
        .not_.is_("gateway_message_id", "null")
        .gte("created_at", since_iso)
        .execute()
        .data
    )


def given_up(since_iso: str) -> list[dict]:
    """Texts that failed for good (no next try left) since `since_iso`, sent to an account holder."""
    return (
        get_client()
        .table(TABLE)
        .select("*")
        .eq("status", "failed")
        .is_("next_try_at", "null")
        .not_.is_("user_id", "null")
        .not_.in_("purpose", ["test", "login code", "stop reply"])  # these never tell the user
        .gte("created_at", since_iso)
        .execute()
        .data
    )
