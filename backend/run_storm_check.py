"""Run the storm check now for every location, for testing (business/storm_alerts.py).

    .venv/bin/python run_storm_check.py

Sends a storm alert only if a storm is really forecast (or an all-clear if a storm alert is active).
"""

import logging

from business import storm_alerts

logging.basicConfig(level=logging.INFO)
print(storm_alerts.run_storm_checks(every_location=True))
