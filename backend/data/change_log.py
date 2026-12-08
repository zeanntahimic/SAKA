"""Data Access Layer for table D5 change_log (every crop add / edit / hide / unhide / delete / undo)."""

from data.supabase_client import get_client

TABLE = "change_log"


def add(entry: dict) -> dict:
    return get_client().table(TABLE).insert(entry).execute().data[0]


def get(log_id: int) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("log_id", log_id).limit(1).execute().data
    return rows[0] if rows else None


def newest(limit: int = 100) -> list[dict]:
    """Newest first (UC14: "Change log: newest first")."""
    return get_client().table(TABLE).select("*").order("changed_at", desc=True).order("log_id", desc=True).limit(limit).execute().data


def mark_undone(log_id: int, undone_by: str, undo_reason: str | None) -> None:
    get_client().table(TABLE).update({"undone_by": undone_by, "undo_reason": undo_reason}).eq("log_id", log_id).execute()
