"""Job search shared by the jobs API and email alerts."""
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from sqlalchemy import or_

from app.models import SEARCH_FILTER_KEYS, Job

_TRUE = {'1', 'true', 'yes', 'on'}


def clean_filters(raw: Dict) -> Dict:
    """Keep only known filter keys with non-empty values."""
    out = {}
    for key in SEARCH_FILTER_KEYS:
        value = raw.get(key)
        if value is None:
            continue
        if isinstance(value, bool):
            if value:
                out[key] = True
            continue
        value = str(value).strip()[:200]
        if not value:
            continue
        if key == 'remote':
            if value.lower() in _TRUE:
                out[key] = True
            continue
        if key == 'country':
            value = value.upper()
        out[key] = value
    return out


def active_jobs_query(now: Optional[datetime] = None):
    now = now or datetime.now(timezone.utc)
    return Job.query.filter(
        Job.is_active.is_(True),
        or_(Job.expiry_date.is_(None), Job.expiry_date > now),
    )


def apply_filters(query, filters: Dict):
    search = filters.get('search')
    if search:
        for word in [w for w in re.split(r'\s+', search) if w][:8]:
            pattern = f'%{word}%'
            query = query.filter(or_(
                Job.title.ilike(pattern),
                Job.company.ilike(pattern),
                Job.description.ilike(pattern),
                Job.location.ilike(pattern),
                Job.category.ilike(pattern),
            ))
    if filters.get('company'):
        query = query.filter(Job.company.ilike(f"%{filters['company']}%"))
    if filters.get('location'):
        query = query.filter(Job.location.ilike(f"%{filters['location']}%"))
    if filters.get('country'):
        query = query.filter(Job.country == filters['country'].upper())
    if filters.get('source'):
        query = query.filter(Job.source == filters['source'])
    if filters.get('job_type'):
        query = query.filter(Job.job_type.ilike(filters['job_type']))
    if filters.get('category'):
        query = query.filter(Job.category.ilike(f"%{filters['category']}%"))
    if filters.get('remote'):
        query = query.filter(Job.is_remote.is_(True))
    if filters.get('days'):
        cutoff = datetime.now(timezone.utc) - timedelta(days=int(filters['days']))
        query = query.filter(Job.pub_date >= cutoff)
    if filters.get('featured'):
        query = query.filter(Job.is_featured.is_(True))
    return query
