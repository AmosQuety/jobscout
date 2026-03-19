# run_scraper_daemon.py — Standalone background daemon
# Scrapes jobs from all enabled sources and saves them to the DB.
# Works without Redis/Celery — just Python + the app's DB.
#
# Usage:
#   python run_scraper_daemon.py               # runs every 4 hours (default)
#   python run_scraper_daemon.py --once        # run once and exit
#   python run_scraper_daemon.py --interval 2  # run every 2 hours

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone

# Ensure project root is in the path so imports work
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import Job, JobFetchLog
from app.scrapers.uganda_scrapers import get_scraper
from app.tasks.job_worker import (
    process_rss_feed,
    is_relevant,
    filter_by_location_reality,
)
from config import JOB_SOURCES, WORKER_CONFIG

# ──────────────────────────────────────────────────
# Logging — writes to both console and a log file
# ──────────────────────────────────────────────────
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(LOG_DIR, "scraper_daemon.log"), encoding="utf-8"),
    ],
)
logger = logging.getLogger("scraper_daemon")


# ──────────────────────────────────────────────────
# Core: scrape one source and save to DB
# ──────────────────────────────────────────────────
def scrape_source(app, source_name: str, source_config: dict) -> dict:
    """
    Fetch jobs from one source and persist new ones to the database.
    Returns a summary dict.
    """
    start = time.time()
    with app.app_context():
        fetch_log = JobFetchLog(
            source=source_name,
            fetch_date=datetime.now(timezone.utc),
            status="running",
        )
        db.session.add(fetch_log)
        db.session.flush()  # get the ID

        try:
            jobs = []
            source_type = source_config.get("type", "scrape")
            source_country = source_config.get("country", "")

            if source_type == "rss":
                url = source_config.get("url", "")
                if url:
                    jobs = process_rss_feed(source_name, url, source_country=source_country)
                else:
                    # Scraper-based RSS (no direct URL)
                    scraper = get_scraper(source_name)
                    if scraper:
                        raw = scraper.scrape()
                        jobs = _filter_jobs(raw, source_country)
            else:
                scraper = get_scraper(source_name)
                if scraper:
                    raw = scraper.scrape()
                    jobs = _filter_jobs(raw, source_country)

            # ── Persist new jobs ──
            jobs_added = 0
            for job_data in jobs:
                exists = Job.query.filter_by(link=job_data.get("link")).first()
                if exists:
                    continue

                if not job_data.get("expiry_date"):
                    base = job_data.get("pub_date") or datetime.now(timezone.utc)
                    job_data["expiry_date"] = base + timedelta(days=30)

                db.session.add(Job(**job_data))
                jobs_added += 1

            db.session.commit()

            # ── Update log ──
            duration = time.time() - start
            fetch_log.jobs_found = len(jobs)
            fetch_log.jobs_added = jobs_added
            fetch_log.status = "success"
            fetch_log.duration_seconds = duration
            db.session.commit()

            logger.info(f"[{source_name}] +{jobs_added} new jobs ({len(jobs)} found) in {duration:.1f}s")
            return {"source": source_name, "jobs_added": jobs_added, "jobs_found": len(jobs)}

        except Exception as exc:
            db.session.rollback()
            logger.error(f"[{source_name}] FAILED: {exc}", exc_info=True)

            fetch_log.status = "failed"
            fetch_log.error_message = str(exc)[:500]
            fetch_log.duration_seconds = time.time() - start
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()

            return {"source": source_name, "jobs_added": 0, "error": str(exc)}


def _filter_jobs(raw_jobs: list, source_country: str) -> list:
    """Apply relevance + location filters to a list of raw job dicts."""
    out = []
    for job in raw_jobs:
        t = str(job.get("title", ""))
        d = str(job.get("description", ""))
        l = str(job.get("location", ""))
        if is_relevant(t, d, l):
            if filter_by_location_reality(job, source_country=source_country):
                out.append(job)
    return out


# ──────────────────────────────────────────────────
# Core: one full cycle across all sources
# ──────────────────────────────────────────────────
def run_cycle(app):
    """Run one full scraping + cleanup cycle."""
    logger.info("═" * 50)
    logger.info("▶  Starting scraping cycle")
    logger.info("═" * 50)

    total_added = 0
    for source_name, source_config in JOB_SOURCES.items():
        if not source_config.get("enabled", True):
            logger.info(f"[{source_name}] skipped (disabled)")
            continue

        result = scrape_source(app, source_name, source_config)
        total_added += result.get("jobs_added", 0)

        # Polite delay between sources
        delay = WORKER_CONFIG.get("REQUEST_DELAY", 2)
        time.sleep(delay)

    # ── Cleanup expired jobs ──
    with app.app_context():
        now = datetime.now(timezone.utc)
        expired = (
            Job.query.filter(
                Job.is_active == True,
                Job.expiry_date != None,
                Job.expiry_date <= now,
            )
            .update({"is_active": False}, synchronize_session=False)
        )
        db.session.commit()
        if expired:
            logger.info(f"Deactivated {expired} expired jobs.")

    logger.info(f"✔  Cycle complete. Total new jobs: {total_added}")
    return total_added


# ──────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="JobScout background scraper daemon")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    parser.add_argument("--interval", type=float, default=4.0, help="Hours between cycles (default: 4)")
    args = parser.parse_args()

    app = create_app()

    logger.info("╔══════════════════════════════════════╗")
    logger.info("║  JobScout Scraper Daemon — Started   ║")
    logger.info(f"║  Mode: {'once' if args.once else f'every {args.interval}h'}                             ║")
    logger.info("╚══════════════════════════════════════╝")

    if args.once:
        run_cycle(app)
        return

    while True:
        try:
            run_cycle(app)
        except Exception as exc:
            logger.critical(f"Cycle crashed unexpectedly: {exc}", exc_info=True)

        interval_seconds = int(args.interval * 3600)
        next_run = datetime.now() + timedelta(seconds=interval_seconds)
        logger.info(f"💤 Sleeping until {next_run.strftime('%H:%M:%S')} ({args.interval}h)")

        # Sleep in 60-second increments so CTRL+C works immediately
        for _ in range(interval_seconds // 60):
            time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Daemon stopped (KeyboardInterrupt).")
        sys.exit(0)
