"""SAKA backend: the starting point of the FastAPI app.

Run it (from the backend folder):
    .venv/bin/uvicorn main:app --reload
Then open http://127.0.0.1:8000/health or http://127.0.0.1:8000/docs

Layers (CLAUDE.md section 3):
    business/  routers + rules for the 6 subsystems   (added use case by use case)
    services/  shared services: weather, SMS, push, scheduler, ...
    data/      the only code that reads and saves records
    access.py  Role and Access Control, checked before business code runs
"""

from fastapi import FastAPI

from business import auth, my_crops, usage, weather_recommendation
from data.supabase_client import get_client

app = FastAPI(title="SAKA backend")
app.include_router(auth.router)
app.include_router(usage.router)
app.include_router(my_crops.router)
app.include_router(weather_recommendation.router)


@app.get("/health")
def health():
    """Shows that the backend is running and can reach the database."""
    try:
        rows = get_client().table("app_config").select("key").limit(1).execute().data
        database = "ok" if rows is not None else "no data"
    except Exception as error:  # show the reason instead of crashing
        database = f"error: {error}"
    return {"backend": "ok", "database": database}
