"""The 6:00 AM daily run (Lucid "Scheduled check": Daily Reminders, Auto-Clear).

Order: harvest reminders, then the "Did you harvest...?" warnings, then removing finished crops.
Started by the Scheduler (services/scheduler.py). To try it by hand:
    .venv/bin/python run_daily_jobs.py            (today)
    .venv/bin/python run_daily_jobs.py 2026-12-09 (as if it were that day)
"""

import logging
from datetime import date

from business import harvest_notifications, my_crops

log = logging.getLogger("saka.daily")


def run(today: date) -> dict:
    summary = {
        "harvest_reminders": harvest_notifications.send_harvest_reminders(today),
        "auto_clear_warnings": harvest_notifications.send_auto_clear_warnings(my_crops.entries_to_warn(today)),
        "auto_cleared": harvest_notifications.send_auto_cleared(my_crops.auto_clear(today)),
    }
    log.info("Daily jobs for %s: %s", today, summary)
    return summary
