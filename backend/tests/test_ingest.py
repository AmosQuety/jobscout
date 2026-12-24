from datetime import datetime, timedelta, timezone

import pytest

from app.models import Job, JobFetchLog
from app.services import ingest
from app.services.ingest import (
    deactivate_expired,
    normalize_job,
    run_all_sources,
    run_source,
    save_jobs,
    should_keep,
)
from app.sources import SourceError

NOW = datetime.now(timezone.utc)


def raw(**overrides):
    data = {
        'title': '  Software   Engineer ',
        'company': 'Outbox',
        'location': 'Kampala, Uganda',
        'link': 'https://jobs.example.org/1',
        'description_html': '<p>Build <b>things</b></p>',
        'job_type': 'full_time',
        'pub_date': (NOW - timedelta(days=1)).isoformat(),
    }
    data.update(overrides)
    return data


def test_normalize_job_cleans_values():
    job = normalize_job(raw(), 'unjobs_ug', {'country': 'UG'}, now=NOW)
    assert job['title'] == 'Software Engineer'
    assert job['description'] == 'Build things'
    assert job['job_type'] == 'Full-time'
    assert job['country'] == 'UG'
    assert job['expiry_date'] > NOW
    assert job['is_remote'] is False


def test_normalize_rejects_bad_links_and_titles():
    assert normalize_job(raw(link='javascript:alert(1)'), 's', {}, now=NOW) is None
    assert normalize_job(raw(title=''), 's', {}, now=NOW) is None


def test_normalize_detects_country_and_remote():
    job = normalize_job(raw(location='Remote - Nairobi'), 'x', {}, now=NOW)
    assert job['country'] == 'KE'
    assert job['is_remote'] is True


def test_should_keep_filters():
    keep = normalize_job(raw(), 'x', {'country': 'UG'}, now=NOW)
    assert should_keep(keep, now=NOW)

    spam = normalize_job(raw(title='Earn from home, registration fee'), 'x', {'country': 'UG'}, now=NOW)
    assert not should_keep(spam, now=NOW)

    old = normalize_job(raw(pub_date=(NOW - timedelta(days=120)).isoformat()), 'x', {'country': 'UG'}, now=NOW)
    assert not should_keep(old, now=NOW)

    closed = normalize_job(raw(expiry_date=(NOW - timedelta(days=1)).isoformat()), 'x', {'country': 'UG'}, now=NOW)
    assert not should_keep(closed, now=NOW)

    us_only = normalize_job(raw(location='USA only', is_remote=True, remote_scope='USA only'), 'remotive', {}, now=NOW)
    assert not should_keep(us_only, now=NOW)
    worldwide = normalize_job(raw(location='Worldwide', is_remote=True, remote_scope='Worldwide'), 'remotive', {}, now=NOW)
    assert should_keep(worldwide, now=NOW)


def test_save_jobs_inserts_updates_and_merges_duplicates(db):
    first = normalize_job(raw(), 'unjobs_ug', {'country': 'UG'}, now=NOW)
    counts = save_jobs([first], now=NOW)
    db.session.commit()
    assert counts['added'] == 1

    # Same link again with a new title -> update, not a new row.
    changed = normalize_job(raw(title='Senior Software Engineer'), 'unjobs_ug', {'country': 'UG'}, now=NOW)
    counts = save_jobs([changed], now=NOW)
    db.session.commit()
    assert counts == {'added': 0, 'updated': 1, 'duplicates': 0}
    assert Job.query.count() == 1
    assert Job.query.first().title == 'Senior Software Engineer'

    # Same vacancy on another board (different link) -> merged.
    twin = normalize_job(raw(title='Senior Software Engineer', link='https://other.example.org/9'),
                         'jobweb_ug', {'country': 'UG'}, now=NOW)
    counts = save_jobs([twin], now=NOW)
    db.session.commit()
    assert counts['duplicates'] == 1
    assert Job.query.count() == 1


def test_deactivate_expired(db):
    db.session.add(Job(title='Old', link='https://x.example/1', source='s',
                       expiry_date=NOW - timedelta(days=1)))
    db.session.add(Job(title='Open', link='https://x.example/2', source='s',
                       expiry_date=NOW + timedelta(days=1)))
    db.session.commit()
    assert deactivate_expired(now=NOW) == 1
    assert Job.query.filter_by(is_active=True).count() == 1


class FakeSource:
    def __init__(self, jobs=None, error=None):
        self.jobs, self.error = jobs or [], error

    def fetch(self):
        if self.error:
            raise self.error
        return self.jobs


def test_run_source_logs_success(db, monkeypatch):
    monkeypatch.setattr(ingest, 'build_source', lambda *a, **k: FakeSource([raw(), raw(link='bad')]))
    result = run_source('unjobs_ug', {'type': 'rss', 'country': 'UG'})
    assert result['status'] == 'success'
    assert result['jobs_added'] == 1 and result['jobs_skipped'] == 1
    log = JobFetchLog.query.one()
    assert log.status == 'success' and log.jobs_found == 2


def test_run_source_logs_failure(db, monkeypatch):
    monkeypatch.setattr(ingest, 'build_source', lambda *a, **k: FakeSource(error=SourceError('HTTP 503 from x')))
    result = run_source('unjobs_ug', {'type': 'rss', 'country': 'UG'})
    assert result['status'] == 'failed'
    log = JobFetchLog.query.one()
    assert log.status == 'failed' and 'HTTP 503' in log.error_message


def test_run_source_respects_min_interval(db, monkeypatch):
    monkeypatch.setattr(ingest, 'build_source', lambda *a, **k: FakeSource([raw()]))
    cfg = {'type': 'remotive', 'min_interval_hours': 6}
    assert run_source('remotive', cfg)['status'] == 'success'
    assert run_source('remotive', cfg)['status'] == 'skipped'
    assert run_source('remotive', cfg, force=True)['status'] == 'success'


def test_run_all_sources(db, monkeypatch):
    monkeypatch.setattr(ingest, 'JOB_SOURCES', {
        'a': {'type': 'rss', 'enabled': True, 'country': 'UG'},
        'b': {'type': 'rss', 'enabled': False},
    })
    monkeypatch.setattr(ingest, 'build_source', lambda *a, **k: FakeSource([raw()]))
    summary = run_all_sources(delay=0)
    assert [r['source'] for r in summary['results']] == ['a']
    assert summary['jobs_added'] == 1


def test_cli_scrape_jobs(app, db, monkeypatch):
    monkeypatch.setattr(ingest, 'JOB_SOURCES', {'a': {'type': 'rss', 'enabled': True, 'country': 'UG'}})
    monkeypatch.setattr(ingest, 'build_source', lambda *a, **k: FakeSource([raw()]))
    monkeypatch.setitem(ingest.WORKER_CONFIG, 'REQUEST_DELAY', 0)
    result = app.test_cli_runner().invoke(args=['scrape-jobs'])
    assert result.exit_code == 0, result.output
    assert '1 new' in result.output


def test_jobs_without_company_are_not_merged(db):
    a = normalize_job(raw(company=None, title='Accountant', link='https://a.example/1'), 'jobweb_ug', {'country': 'UG'}, now=NOW)
    b = normalize_job(raw(company=None, title='Accountant', link='https://b.example/2'), 'jobweb_ug', {'country': 'UG'}, now=NOW)
    counts = save_jobs([a, b], now=NOW)
    db.session.commit()
    assert counts['added'] == 2
