"""SAKA backend: the starting point of the FastAPI app.

Run it (from the backend folder):
    .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --reload
Then open http://127.0.0.1:8000/health or http://127.0.0.1:8000/docs

Layers (CLAUDE.md section 3):
    business/  routers + rules for the 6 subsystems   (added use case by use case)
    services/  shared services: weather, SMS, push, scheduler, ...
    data/      the only code that reads and saves records
    access.py  Role and Access Control, checked before business code runs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import config

from business import (
    admin_accounts,
    ai_planning,
    auth,
    crop_changes,
    quick_tour,
    crops,
    daily_jobs,
    demo,
    my_crops,
    notifications,
    settings,
    sms_alerts,
    statistics,
    storm_alerts,
    suggestions,
    usage,
    weather_recommendation,
)
from data.supabase_client import get_client
from services import scheduler

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """The Scheduler runs inside the backend: started with it, stopped with it."""
    scheduler.start(daily_jobs.run, storm_alerts.run_storm_checks, sms_alerts.run_sms_job)
    yield
    scheduler.stop()


app = FastAPI(title="SAKA backend", lifespan=lifespan)
# The app's browser version (Expo web on port 8081, e.g. Safari on an iPhone on the same Wi-Fi)
# may call the backend. Only this computer and local-network addresses are allowed, not the internet.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+):8081",
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(admin_accounts.invite_router)
app.include_router(admin_accounts.router)
app.include_router(crop_changes.router)
app.include_router(quick_tour.router)
app.include_router(usage.router)
app.include_router(my_crops.router)
app.include_router(weather_recommendation.router)
app.include_router(notifications.router)
app.include_router(crops.router)
app.include_router(settings.router)
app.include_router(ai_planning.router)
app.include_router(suggestions.router)
app.include_router(statistics.router)
app.include_router(sms_alerts.router)
app.include_router(sms_alerts.admin_router)
# Demo mode (showcase): only when DEMO_MODE=true; otherwise every /demo route answers 404 and is not listed in /docs.
app.include_router(demo.router, include_in_schema=config.DEMO_MODE)


@app.get("/health")
def health():
    """Shows that the backend is running and can reach the database."""
    try:
        rows = get_client().table("app_config").select("key").limit(1).execute().data
        database = "ok" if rows is not None else "no data"
    except Exception as error:  # show the reason instead of crashing
        database = f"error: {error}"
    return {"backend": "ok", "database": database}
