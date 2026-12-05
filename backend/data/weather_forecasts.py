"""Data Access Layer for table D12 weather_forecasts."""

from data.supabase_client import get_client


def latest(psgc_code: str) -> dict | None:
    rows = (
        get_client()
        .table("weather_forecasts")
        .select("*")
        .eq("psgc_code", psgc_code)
        .order("retrieved_at", desc=True)
        .limit(1)
        .execute()
        .data
    )
    return rows[0] if rows else None


def add(forecast: dict) -> dict:
    return get_client().table("weather_forecasts").insert(forecast).execute().data[0]
