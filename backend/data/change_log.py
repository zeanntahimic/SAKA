"""Data Access Layer for table D5 change_log (every crop add / edit / hide / unhide / delete / undo)."""

from data.supabase_client import get_client


def add(entry: dict) -> dict:
    return get_client().table("change_log").insert(entry).execute().data[0]
