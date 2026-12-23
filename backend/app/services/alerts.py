"""Email digests for saved searches ("job alerts")."""
import html
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from flask import current_app

from app.models import Job, SavedSearch, User, db
from app.services.mailer import send_email
from app.services.search import active_jobs_query, apply_filters
from app.services.tokens import make_unsubscribe_token
from config import JOB_SOURCES

logger = logging.getLogger(__name__)

MAX_JOBS_PER_EMAIL = 20
_PERIODS = {'daily': timedelta(days=1), 'weekly': timedelta(days=7)}


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def is_due(search: SavedSearch, now: datetime) -> bool:
    period = _PERIODS.get(search.frequency)
    if period is None:
        return False
    last = _aware(search.last_sent_at) or _aware(search.created_at)
    # Small grace so a daily run at roughly the same time still fires.
    return last is None or now - last >= period - timedelta(minutes=30)


def matching_new_jobs(search: SavedSearch, since: datetime, limit: int = MAX_JOBS_PER_EMAIL) -> List[Job]:
    excluded = [name for name, cfg in JOB_SOURCES.items() if cfg.get('exclude_from_alerts')]
    query = apply_filters(active_jobs_query(), search.filters or {})
    query = query.filter(Job.created_at > since)
    if excluded:
        query = query.filter(Job.source.notin_(excluded))
    return query.order_by(Job.pub_date.desc()).limit(limit).all()


def _render(user: User, search: SavedSearch, jobs: List[Job]) -> Dict[str, str]:
    base = current_app.config['FRONTEND_URL']
    unsubscribe = f"{base}/alerts/unsubscribe?token={make_unsubscribe_token(search)}"
    manage = f'{base}/alerts'
    count = len(jobs)
    subject = f'{count} new job{"s" if count != 1 else ""} for "{search.name}"'

    lines = [f'Hi {user.first_name},', '', f'New jobs matching your JobScout alert "{search.name}":', '']
    items = []
    for job in jobs:
        where = ', '.join(filter(None, [job.company, job.location]))
        url = f'{base}/jobs/{job.id}'
        lines.append(f'- {job.title}' + (f' ({where})' if where else ''))
        lines.append(f'  {url}')
        items.append(
            f'<li style="margin-bottom:12px"><a href="{html.escape(url)}" '
            f'style="color:#15803d;font-weight:600">{html.escape(job.title)}</a>'
            + (f'<br><span style="color:#64748b">{html.escape(where)}</span>' if where else '')
            + '</li>'
        )
    lines += ['', f'Manage your alerts: {manage}', f'Stop this alert: {unsubscribe}']
    body_html = (
        f'<p>Hi {html.escape(user.first_name)},</p>'
        f'<p>New jobs matching your JobScout alert <strong>{html.escape(search.name)}</strong>:</p>'
        f'<ul style="padding-left:18px">{"".join(items)}</ul>'
        f'<p style="font-size:12px;color:#64748b"><a href="{html.escape(manage)}">Manage alerts</a> · '
        f'<a href="{html.escape(unsubscribe)}">Stop this alert</a></p>'
    )
    return {'subject': subject, 'text': '\n'.join(lines), 'html': body_html}


def send_due_alerts(now: Optional[datetime] = None) -> Dict[str, int]:
    """Email every saved search that is due and has new matches."""
    now = now or datetime.now(timezone.utc)
    stats = {'checked': 0, 'sent': 0, 'empty': 0, 'failed': 0}
    searches = (
        SavedSearch.query.join(User)
        .filter(SavedSearch.frequency.in_(list(_PERIODS)), User.is_active.is_(True))
        .all()
    )
    for search in searches:
        if not is_due(search, now):
            continue
        stats['checked'] += 1
        since = _aware(search.last_sent_at) or _aware(search.created_at) or now - _PERIODS[search.frequency]
        jobs = matching_new_jobs(search, since)
        if not jobs:
            stats['empty'] += 1
            search.last_sent_at = now
            continue
        message = _render(search.user, search, jobs)
        if send_email(search.user.email, message['subject'], message['text'], message['html']):
            stats['sent'] += 1
            search.last_sent_at = now
        else:
            stats['failed'] += 1
    db.session.commit()
    logger.info('Alerts: %s', stats)
    return stats
