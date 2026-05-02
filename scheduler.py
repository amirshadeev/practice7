"""
scheduler.py
------------
Runs the batch prediction job on a fixed interval using the
`schedule` library. Default: every 5 minutes.

Usage:
    python scheduler.py              # every 5 min (default)
    INTERVAL_MINUTES=10 python scheduler.py
"""

import os
import time
import logging
import schedule

# Make sure the scripts package is importable
import sys
sys.path.insert(0, os.path.dirname(__file__))

from scripts.predict_batch import run_batch

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log"),
    ],
)
log = logging.getLogger(__name__)

INTERVAL = int(os.getenv("INTERVAL_MINUTES", 5))

def job():
    try:
        run_batch()
    except Exception as e:
        log.error(f"❌ Unhandled error in batch job: {e}")

if __name__ == "__main__":
    log.info(f"🚀 Scheduler starting — will run every {INTERVAL} minute(s)")

    # Run immediately on start, then on schedule
    job()

    schedule.every(INTERVAL).minutes.do(job)

    while True:
        schedule.run_pending()
        time.sleep(30)   # check every 30 s — low CPU overhead