"""Run the 6:00 AM daily jobs now, for testing (business/daily_jobs.py).

    .venv/bin/python run_daily_jobs.py             # as today
    .venv/bin/python run_daily_jobs.py 2026-12-09  # as if it were 9 Dec 2026
"""

import logging
import sys
from datetime import date

from business import daily_jobs
from services import clock

logging.basicConfig(level=logging.INFO)
day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else clock.today()
print(daily_jobs.run(day))
