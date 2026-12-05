"""Data Access Layer for table D18 season_alerts (one row per location and day a season alert went out)."""

from datetime import date

from data.supabase_client import get_client


def add(alert: dict) -> dict:
    return get_client().table("season_alerts").insert(alert).execute().data[0]


def sent_on(psgc_code: str, day: date) -> bool:
    """Was this location's season alert already sent today (the daily job may run twice)?"""
    rows = (
        get_client()
        .table("season_alerts")
        .select("alert_id")
        .eq("psgc_code", psgc_code)
        .eq("sent_date", day.isoformat())
        .limit(1)
        .execute()
        .data
    )
    return bool(rows)
