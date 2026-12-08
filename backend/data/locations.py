"""Data Access Layer for table D11 locations."""

from data.supabase_client import get_client


def exists(psgc_code: str) -> bool:
    rows = get_client().table("locations").select("psgc_code").eq("psgc_code", psgc_code).limit(1).execute().data
    return bool(rows)


def get(psgc_code: str) -> dict | None:
    rows = get_client().table("locations").select("*").eq("psgc_code", psgc_code).limit(1).execute().data
    return rows[0] if rows else None


def get_many(psgc_codes: list[str]) -> list[dict]:
    if not psgc_codes:
        return []
    return get_client().table("locations").select("*").in_("psgc_code", psgc_codes).execute().data


def set_storm_alert_level(psgc_code: str, level: str) -> None:
    """'Clear' or 'Storm' (Lucid "Location" states: Clear <-> Storm Alert Active)."""
    get_client().table("locations").update({"storm_alert_level": level}).eq("psgc_code", psgc_code).execute()


def all_locations() -> list[dict]:
    return get_client().table("locations").select("psgc_code, province, city_municipality").order("city_municipality").execute().data
