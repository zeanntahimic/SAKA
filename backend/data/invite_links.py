"""Data Access Layer for table D2 invite_links (admin invite links made by a Master Admin, UC14)."""

from data.supabase_client import get_client

TABLE = "invite_links"


def add(link: dict) -> dict:
    return get_client().table(TABLE).insert(link).execute().data[0]


def get(invite_id: int) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("invite_id", invite_id).limit(1).execute().data
    return rows[0] if rows else None


def find_by_code(link_code: str) -> dict | None:
    rows = get_client().table(TABLE).select("*").eq("link_code", link_code).limit(1).execute().data
    return rows[0] if rows else None


def newest(limit: int = 50) -> list[dict]:
    return get_client().table(TABLE).select("*").order("created_at", desc=True).limit(limit).execute().data


def update(invite_id: int, fields: dict) -> None:
    get_client().table(TABLE).update(fields).eq("invite_id", invite_id).execute()
