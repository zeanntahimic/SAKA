"""Data Access Layer for table D13 weather_checks (results of "Check Planting" and "Check Harvest")."""

from data.supabase_client import get_client


def add(check: dict) -> dict:
    return get_client().table("weather_checks").insert(check).execute().data[0]
