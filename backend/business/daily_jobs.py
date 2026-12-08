"""The 6:00 AM daily run (Lucid "Scheduled check": Daily Reminders, Auto-Clear, Season Check).

Order: harvest reminders, then the "Did you harvest...?" warnings, then removing finished crops,
then the season check (on the 1st of a month: crops whose planting season starts, UC11),
then the Season Check Service (season periods for the Crop Calendar, UC17),
then the daily usage totals (Statistics, UC16).
Started by the Scheduler (services/scheduler.py). To try it by hand:
    .venv/bin/python run_daily_jobs.py            (today)
    .venv/bin/python run_daily_jobs.py 2026-12-09 (as if it were that day)
"""

import logging
from datetime import date

from business import harvest_notifications, my_crops, season_alerts, statistics
from services import season_check

log = logging.getLogger("saka.daily")


def run(today: date) -> dict:
    summary = {
        "harvest_reminders": harvest_notifications.send_harvest_reminders(today),
        "auto_clear_warnings": harvest_notifications.send_auto_clear_warnings(my_crops.entries_to_warn(today)),
        "auto_cleared": harvest_notifications.send_auto_cleared(my_crops.auto_clear(today)),
        "season_alerts": season_alerts.send_season_alerts(today),
        "season_periods_added": season_check.update_season_periods(today),
        "usage_totals_saved": statistics.update_daily_totals(today),
    }
    log.info("Daily jobs for %s: %s", today, summary)
    return summary
