"""Data Access Layer for table D19 storm_alerts (one row per storm alert, advisory or all-clear sent for a location)."""

from data.supabase_client import get_client


def add(alert: dict) -> dict:
    return get_client().table("storm_alerts").insert(alert).execute().data[0]
