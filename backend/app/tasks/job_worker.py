# app/tasks/job_worker.py - Celery tasks (optional; the scraper daemon does the same without Redis)
#
# Run with:
#   celery -A app.tasks.job_worker worker --loglevel=info
#   celery -A app.tasks.job_worker beat   --loglevel=info
import logging

from app import create_app
from app.extensions import celery

logger = logging.getLogger(__name__)

_flask_app = None


def _app():
    """Create the Flask app once per worker process."""
    global _flask_app
    if _flask_app is None:
        _flask_app = create_app()
    return _flask_app


@celery.task(name='app.tasks.fetch_jobs_from_source')
def fetch_jobs_from_source(source_name: str, force: bool = False):
    from app.services.ingest import run_source
    with _app().app_context():
        return run_source(source_name, force=force)


@celery.task(name='app.tasks.fetch_all_jobs')
def fetch_all_jobs(force: bool = False):
    from app.services.ingest import run_all_sources
    with _app().app_context():
        summary = run_all_sources(force=force)
        return {k: v for k, v in summary.items() if k != 'results'}


@celery.task(name='app.tasks.send_job_alerts')
def send_job_alerts():
    from app.services.alerts import send_due_alerts
    with _app().app_context():
        return send_due_alerts()


@celery.task(name='app.tasks.cleanup_old_jobs')
def cleanup_old_jobs():
    from app.services.ingest import deactivate_expired
    with _app().app_context():
        return {'jobs_deactivated': deactivate_expired()}


celery.conf.beat_schedule = {
    'fetch-jobs-every-4-hours': {
        'task': 'app.tasks.fetch_all_jobs',
        'schedule': 4 * 3600.0,
    },
    'send-alerts-hourly': {
        'task': 'app.tasks.send_job_alerts',
        'schedule': 3600.0,
    },
    'cleanup-expired-daily': {
        'task': 'app.tasks.cleanup_old_jobs',
        'schedule': 86400.0,
    },
}

# Bind Celery's config (broker URL etc.) to the Flask app's settings.
_app()
