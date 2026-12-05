"""Data Access Layer for table D10 season_periods and the settings table season_months."""

from data.supabase_client import get_client


def usual_months() -> list[dict]:
    """The usual season months built into the app, per province (team decision for Cebu)."""
    return get_client().table("season_months").select("*").execute().data


def existing(province: str) -> list[dict]:
    return get_client().table("season_periods").select("season_type, start_date").eq("province", province).execute().data


def add_many(periods: list[dict]) -> None:
    if periods:
        get_client().table("season_periods").insert(periods).execute()
