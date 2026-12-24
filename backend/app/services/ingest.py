"""The one pipeline that brings jobs into the database.

The CLI (`flask scrape-jobs`), the scraper daemon and the Celery tasks all call
:func:`run_all_sources` / :func:`run_source`, so they behave the same way:

1. fetch raw jobs from a source (official API or feed),
2. clean and normalise them (plain-text description, job type, country,
   remote flag, expiry date),
3. drop spam, stale posts and remote jobs not open to East Africa,
4. insert new jobs, refresh ones we already have, and merge the same vacancy
   posted on several boards,
5. record the run in ``job_fetch_logs`` for the admin health page.
"""
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional

from app.models import Job, JobFetchLog, db
from app.sources import PoliteClient, SourceError, build_source
from app.utils.text import (
    clean_text,
    detect_country,
    html_to_text,
    job_fingerprint,
    looks_remote,
    normalize_job_type,
    parse_datetime,
)
from config import (
    JOB_SOURCES,
    NEGATIVE_KEYWORDS,
    REMOTE_ALLOWED_LOCATION_TERMS,
    WORKER_CONFIG,
)

logger = logging.getLogger(__name__)

_NEGATIVE = re.compile(r'\b(' + '|'.join(re.escape(k) for k in NEGATIVE_KEYWORDS) + r')\b', re.I)


# ──────────────────────────────────────────────────────────────
# Normalisation
# ──────────────────────────────────────────────────────────────

def normalize_job(raw: Dict, source_name: str, source_config: Optional[dict] = None,
                  now: Optional[datetime] = None) -> Optional[Dict]:
    """Turn one raw source dict into Job column values, or None to skip it."""
    source_config = source_config or JOB_SOURCES.get(source_name, {})
    now = now or datetime.now(timezone.utc)

    title = clean_text(raw.get('title'))[:500]
    link = (raw.get('link') or '').strip()
    if not title or not link.startswith(('http://', 'https://')) or len(link) > 2048:
        return None

    company = clean_text(raw.get('company')) or None
    if company and company.lower() in {'n/a', 'na', 'unknown', 'none'}:
        company = None
    location = clean_text(raw.get('location')) or None

    description = ''
    if raw.get('description_html'):
        description = html_to_text(raw['description_html'])
    if not description and raw.get('description'):
        description = html_to_text(raw['description'])

    pub_date = parse_datetime(raw.get('pub_date'))
    if pub_date and pub_date > now + timedelta(days=1):
        pub_date = now  # some feeds put the closing date here
    expiry_date = parse_datetime(raw.get('expiry_date'))
    if expiry_date is None:
        expiry_date = (pub_date or now) + timedelta(days=WORKER_CONFIG['JOB_TTL_DAYS'])

    remote_scope = raw.get('remote_scope') or ''
    is_remote = raw.get('is_remote')
    if is_remote is None:
        is_remote = looks_remote(location or '', title)

    country = (raw.get('country') or source_config.get('country')
               or detect_country(location or '', title) or None)

    return {
        'title': title,
        'company': company[:255] if company else None,
        'location': location[:255] if location else None,
        'link': link,
        'description': description or None,
        'source': source_name,
        'job_type': normalize_job_type(raw.get('job_type'), title),
        'pub_date': pub_date or now,
        'expiry_date': expiry_date,
        'country': country.upper()[:2] if country else None,
        'is_remote': bool(is_remote),
        'category': clean_text(raw.get('category'))[:255] or None,
        'salary': clean_text(raw.get('salary'))[:255] or None,
        'external_id': (str(raw.get('external_id'))[:255] if raw.get('external_id') else None),
        '_remote_scope': remote_scope,
    }


def should_keep(job: Dict, now: Optional[datetime] = None) -> bool:
    """Decide whether a normalised job belongs on JobScout."""
    now = now or datetime.now(timezone.utc)
    text = ' '.join(filter(None, [job['title'], job.get('company'), (job.get('description') or '')[:2000]]))
    if _NEGATIVE.search(text):
        return False
    if job['expiry_date'] and job['expiry_date'] < now:
        return False
    if job['pub_date'] and job['pub_date'] < now - timedelta(days=WORKER_CONFIG['STALE_THRESHOLD_DAYS']):
        return False
    # Remote jobs without an East African country must be open to people here.
    if job['is_remote'] and not job['country']:
        scope = (job.get('_remote_scope') or job.get('location') or '').lower()
        if scope and not any(term in scope for term in REMOTE_ALLOWED_LOCATION_TERMS):
            return False
    return True


# ──────────────────────────────────────────────────────────────
# Persistence
# ──────────────────────────────────────────────────────────────

def _aware(dt):
    if dt is None or not isinstance(dt, datetime):
        return dt
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


_UPDATABLE = ['title', 'company', 'location', 'description', 'job_type', 'expiry_date',
              'country', 'is_remote', 'category', 'salary', 'external_id']


def save_jobs(jobs: Iterable[Dict], now: Optional[datetime] = None) -> Dict[str, int]:
    """Insert new jobs and refresh existing ones. Caller commits."""
    now = now or datetime.now(timezone.utc)
    counts = {'added': 0, 'updated': 0, 'duplicates': 0}
    batch_links = set()
    batch_prints = set()

    for job in jobs:
        values = {k: v for k, v in job.items() if not k.startswith('_')}
        # Only jobs that name their employer can be matched across boards:
        # two "Accountant" posts with no company are probably different jobs.
        values['fingerprint'] = (
            job_fingerprint(values['title'], values['company'], values['country'])
            if values['company'] else None
        )
        fp = values['fingerprint']
        if values['link'] in batch_links or (fp and fp in batch_prints):
            counts['duplicates'] += 1
            continue
        batch_links.add(values['link'])
        if fp:
            batch_prints.add(fp)

        existing = Job.query.filter_by(link=values['link']).first()
        if existing is None:
            # Same vacancy already listed from another board?
            twin = Job.query.filter(
                Job.fingerprint == fp,
                Job.is_active.is_(True),
            ).first() if fp else None
            if twin is not None:
                twin.last_seen_at = now
                if values['expiry_date'] and (twin.expiry_date is None
                                              or values['expiry_date'] > _aware(twin.expiry_date)):
                    twin.expiry_date = values['expiry_date']
                if not twin.description and values['description']:
                    twin.description = values['description']
                counts['duplicates'] += 1
                continue

            db.session.add(Job(**values, last_seen_at=now, is_active=True))
            counts['added'] += 1
            continue

        changed = False
        for key in _UPDATABLE:
            new = values.get(key)
            if new is not None and _aware(getattr(existing, key)) != new:
                setattr(existing, key, new)
                changed = True
        existing.fingerprint = values['fingerprint']
        existing.last_seen_at = now
        if not existing.is_active and (existing.expiry_date is None or _aware(existing.expiry_date) > now):
            existing.is_active = True
            changed = True
        if changed:
            counts['updated'] += 1
    return counts


def deactivate_expired(now: Optional[datetime] = None) -> int:
    now = now or datetime.now(timezone.utc)
    count = (
        Job.query.filter(Job.is_active.is_(True), Job.expiry_date.isnot(None), Job.expiry_date <= now)
        .update({'is_active': False}, synchronize_session=False)
    )
    db.session.commit()
    return count


# ──────────────────────────────────────────────────────────────
# Running sources
# ──────────────────────────────────────────────────────────────

def enabled_sources(only: Optional[List[str]] = None) -> Dict[str, dict]:
    out = {}
    for name, cfg in JOB_SOURCES.items():
        if only:
            if name in only:
                out[name] = cfg
        elif cfg.get('enabled', True):
            out[name] = cfg
    return out


def _ran_recently(source_name: str, hours: float, now: datetime) -> bool:
    last = (
        JobFetchLog.query.filter_by(source=source_name, status='success')
        .order_by(JobFetchLog.fetch_date.desc()).first()
    )
    if not last or not last.fetch_date:
        return False
    fetched = last.fetch_date if last.fetch_date.tzinfo else last.fetch_date.replace(tzinfo=timezone.utc)
    return now - fetched < timedelta(hours=hours)


def run_source(source_name: str, source_config: Optional[dict] = None,
               client: Optional[PoliteClient] = None, force: bool = False) -> Dict:
    """Fetch, clean and save one source. Must run inside an app context."""
    source_config = source_config or JOB_SOURCES.get(source_name)
    if source_config is None:
        return {'source': source_name, 'status': 'failed', 'error': 'unknown source'}

    now = datetime.now(timezone.utc)
    min_hours = source_config.get('min_interval_hours')
    if min_hours and not force and _ran_recently(source_name, min_hours, now):
        logger.info('[%s] skipped: last run was under %sh ago', source_name, min_hours)
        return {'source': source_name, 'status': 'skipped', 'jobs_added': 0}

    start = time.time()
    log = JobFetchLog(source=source_name, fetch_date=now, status='running')
    db.session.add(log)
    db.session.commit()

    try:
        source = build_source(source_name, source_config, client=client)
        if source is None:
            raise SourceError(f"unknown source type {source_config.get('type')!r}")
        raw_jobs = source.fetch()

        normalised = []
        skipped = 0
        for raw in raw_jobs:
            try:
                job = normalize_job(raw, source_name, source_config, now=now)
            except Exception:  # one bad entry must not sink the run
                logger.exception('[%s] could not normalise an entry', source_name)
                job = None
            if job is None or not should_keep(job, now=now):
                skipped += 1
                continue
            normalised.append(job)

        counts = save_jobs(normalised, now=now)
        log.status = 'success'
        log.jobs_found = len(raw_jobs)
        log.jobs_added = counts['added']
        log.jobs_updated = counts['updated']
        log.jobs_skipped = skipped + counts['duplicates']
        log.duration_seconds = time.time() - start
        db.session.commit()
        logger.info('[%s] %d found, %d new, %d updated, %d skipped in %.1fs', source_name,
                    log.jobs_found, log.jobs_added, log.jobs_updated, log.jobs_skipped,
                    log.duration_seconds)
        return {'source': source_name, 'status': 'success', 'jobs_found': log.jobs_found,
                'jobs_added': log.jobs_added, 'jobs_updated': log.jobs_updated,
                'jobs_skipped': log.jobs_skipped}

    except Exception as exc:
        db.session.rollback()
        message = str(exc) if isinstance(exc, SourceError) else f'{type(exc).__name__}: {exc}'
        if not isinstance(exc, SourceError):
            logger.exception('[%s] failed', source_name)
        else:
            logger.warning('[%s] failed: %s', source_name, message)
        log = db.session.get(JobFetchLog, log.id) or log
        log.status = 'failed'
        log.error_message = message[:500]
        log.duration_seconds = time.time() - start
        db.session.add(log)
        db.session.commit()
        return {'source': source_name, 'status': 'failed', 'jobs_added': 0, 'error': message}


def run_all_sources(only: Optional[List[str]] = None, force: bool = False,
                    delay: Optional[float] = None) -> Dict:
    """Run every enabled source, then retire expired jobs."""
    delay = WORKER_CONFIG['REQUEST_DELAY'] if delay is None else delay
    client = PoliteClient()
    results = []
    sources = enabled_sources(only)
    for index, (name, cfg) in enumerate(sources.items()):
        results.append(run_source(name, cfg, client=client, force=force))
        if delay and index < len(sources) - 1:
            time.sleep(delay)
    expired = deactivate_expired()
    return {
        'results': results,
        'jobs_added': sum(r.get('jobs_added', 0) for r in results),
        'failed': [r['source'] for r in results if r.get('status') == 'failed'],
        'expired': expired,
    }

