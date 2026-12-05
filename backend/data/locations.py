"""Data Access Layer for table D11 locations."""

from data.supabase_client import get_client


def exists(psgc_code: str) -> bool:
    rows = get_client().table("locations").select("psgc_code").eq("psgc_code", psgc_code).limit(1).execute().data
    return bool(rows)


def get(psgc_code: str) -> dict | None:
    rows = get_client().table("locations").select("*").eq("psgc_code", psgc_code).limit(1).execute().data
    return rows[0] if rows else None
