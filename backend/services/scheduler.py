"""Infrastructure Services: Scheduler (APScheduler inside the FastAPI service, Asia/Manila time).

Jobs so far:
  * 6:00 AM every day: harvest reminders, auto-clear warnings, auto-clear (business/daily_jobs.py).
Coming with later use cases: storm checks every 3 hours (every hour during a storm), the daily
season check, and the daily statistics totals.

If the backend was off at 6:00 AM, the job still runs when it starts again within 3 hours.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from config import TIME_ZONE
from services import clock

log = logging.getLogger("saka.scheduler")

MISSED_RUN_GRACE_SECONDS = 3 * 60 * 60

_scheduler: BackgroundScheduler | None = None


def start(daily_job) -> None:
    """daily_job(today) is called at 6:00 AM Philippine time."""
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler(timezone=TIME_ZONE)
    _scheduler.add_job(
        lambda: daily_job(clock.today()),
        trigger="cron",
        hour=6,
        minute=0,
        id="daily_6am",
        coalesce=True,
        misfire_grace_time=MISSED_RUN_GRACE_SECONDS,
    )
    _scheduler.start()
    log.info("Scheduler started: daily jobs at 6:00 AM (%s)", TIME_ZONE)


def stop() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
