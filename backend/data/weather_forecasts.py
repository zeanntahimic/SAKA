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
    try:
        return get_client().table("weather_forecasts").insert(forecast).execute().data[0]
    except Exception as problem:
        # Migration 20261209010000_weather_codes.sql not run yet: save without the weather codes.
        if "hourly_weather_code" not in str(problem) or "hourly_weather_code" not in forecast:
            raise
        without_codes = {key: value for key, value in forecast.items() if key != "hourly_weather_code"}
        return get_client().table("weather_forecasts").insert(without_codes).execute().data[0]
