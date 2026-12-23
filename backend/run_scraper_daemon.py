# run_scraper_daemon.py — Standalone background worker (no Redis/Celery needed)
#
# Each cycle it fetches every enabled source, retires expired jobs and sends
# any job alerts that are due.
#
# Usage:
#   python run_scraper_daemon.py               # every 4 hours (default)
#   python run_scraper_daemon.py --once        # one cycle, then exit (good for cron)
#   python run_scraper_daemon.py --interval 2  # every 2 hours
#   python run_scraper_daemon.py --once --source unjobs_ug --force

import argparse
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import portalocker  # noqa: E402

from app import create_app  # noqa: E402

logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("scraper_daemon")

LOCK_PATH = os.getenv('SCRAPER_LOCK_FILE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.scraper.lock'))
_stop = False


def _handle_stop(signum, frame):  # pragma: no cover - signal handling
    global _stop
    _stop = True
    logger.info("Stop requested; finishing the current step.")


def run_cycle(app, only=None, force=False, send_alerts=True):
    """One full cycle. Returns the number of new jobs."""
    from app.services.alerts import send_due_alerts
    from app.services.ingest import run_all_sources

    with app.app_context():
        summary = run_all_sources(only=only, force=force)
        logger.info("Cycle done: %d new jobs, %d expired, failed sources: %s",
                    summary['jobs_added'], summary['expired'], ', '.join(summary['failed']) or 'none')
        if send_alerts:
            try:
                send_due_alerts()
            except Exception:
                logger.exception("Sending alerts failed")
    return summary['jobs_added']


def main():
    parser = argparse.ArgumentParser(description="JobScout background scraper")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    parser.add_argument("--interval", type=float, default=float(os.getenv('SCRAPER_INTERVAL_HOURS', 4)),
                        help="Hours between cycles (default: 4)")
    parser.add_argument("--source", action="append", help="Only run this source (repeatable)")
    parser.add_argument("--force", action="store_true", help="Ignore per-source minimum intervals")
    parser.add_argument("--no-alerts", action="store_true", help="Don't send email alerts")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    app = create_app()
    logger.info("JobScout scraper started (%s)", 'once' if args.once else f'every {args.interval}h')

    while True:
        try:
            # The lock stops two scrapers (e.g. cron + daemon) running at once.
            with portalocker.Lock(LOCK_PATH, timeout=0, fail_when_locked=True):
                run_cycle(app, only=args.source, force=args.force, send_alerts=not args.no_alerts)
        except portalocker.exceptions.LockException:
            logger.warning("Another scraper run is in progress; skipping this cycle.")
        except Exception:
            logger.critical("Cycle crashed unexpectedly", exc_info=True)

        if args.once or _stop:
            return

        next_run = datetime.now() + timedelta(hours=args.interval)
        logger.info("Sleeping until %s", next_run.strftime('%Y-%m-%d %H:%M'))
        deadline = time.monotonic() + args.interval * 3600
        while time.monotonic() < deadline and not _stop:
            time.sleep(min(30, max(deadline - time.monotonic(), 0)))
        if _stop:
            return


if __name__ == "__main__":
    main()
