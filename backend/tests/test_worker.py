import pytest
import responses as rsps
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

from app.tasks.job_worker import (
    is_relevant,
    filter_by_location_reality,
    is_stale,
    extract_location_from_text,
    extract_company_and_title,
    process_rss_feed,
    fetch_jobs_from_source,
    fetch_all_jobs,
    cleanup_old_jobs
)
from app.models import Job, JobFetchLog

def test_is_relevant():
    assert is_relevant("Software Engineer", "Looking for python developer") is True
    assert is_relevant("Cashier", "Looking for retail worker") is False
    assert is_relevant("Data Analyst", "Remote data analyst position") is True
    assert is_relevant("Software Engineer", "Must have 10 years experience as senior engineer", location="Remote") is True
    # Negative keyword takes precedence
    assert is_relevant("Software Engineer", "Must be eu only") is False

def test_filter_by_location_reality():
    assert filter_by_location_reality({'title': 'Dev', 'location': 'Remote'}) is True
    assert filter_by_location_reality({'title': 'Dev', 'location': 'Kampala'}, 'UG') is True
    assert filter_by_location_reality({'title': 'Dev', 'location': 'New York, US citizen only'}) is False
    assert filter_by_location_reality({'title': 'Dev', 'location': 'Nairobi'}, 'US') is False

def test_is_stale():
    now = datetime.now(timezone.utc)
    assert is_stale(now - timedelta(days=5), threshold_days=30) is False
    assert is_stale(now - timedelta(days=40), threshold_days=30) is True

def test_extract_location_from_text():
    assert extract_location_from_text("Job in Kampala, Uganda") == "Kampala"
    assert extract_location_from_text("Job in Nairobi") == "Nairobi"
    assert extract_location_from_text("Somewhere else completely") == "Remote"

def test_extract_company_and_title():
    # Basic
    c, t = extract_company_and_title({"title": "Dev", "company": "Test Co"}, 'source')
    assert c == "Test Co"
    
    # WeWorkRemotely
    c, t = extract_company_and_title({"title": "Awesome Co : Senior Dev"}, 'weworkremotely')
    assert c == "Awesome Co"
    assert t == "Senior Dev"
    
    # RemoteOK
    c, t = extract_company_and_title({
        "title": "Backend", 
        "description": "Software engineer at Cool Startup."
    }, 'remoteok')
    assert c == "Cool Startup"
    
    # Author fallback
    c, t = extract_company_and_title({"title": "Dev", "author": "MyCompany"}, 'source')
    assert c == "MyCompany"

@rsps.activate
def test_process_rss_feed():
    xml = """<?xml version="1.0"?>
    <rss version="2.0">
      <channel>
        <item>
          <title>Software Engineer at TestCo</title>
          <link>http://example.com/job1</link>
          <description>Great Python job. Remote.</description>
          <pubDate>Mon, 01 Jan 2030 00:00:00 +0000</pubDate>
        </item>
      </channel>
    </rss>
    """
    rsps.add(rsps.GET, 'http://testfeed.com', body=xml)
    
    jobs = process_rss_feed('test_source', 'http://testfeed.com', 'UG')
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'Software Engineer at TestCo'
    assert jobs[0]['company'] == 'N/A' # Extracted from basic feed without special format
    assert 'Remote' in jobs[0]['location']

@patch('app.tasks.job_worker.create_app')
def test_cleanup_old_jobs(mock_create, app, db):
    mock_create.return_value = app
    with app.app_context():
        now = datetime.now(timezone.utc)
        job1 = Job(title="Old Job", link="http://job1", pub_date=now - timedelta(days=100), source="test", is_active=True)
        job2 = Job(title="New Job", link="http://job2", pub_date=now - timedelta(days=10), source="test", is_active=True)
        
        db.session.add_all([job1, job2])
        db.session.commit()
        
        res = cleanup_old_jobs(days=90)
        assert res['jobs_deactivated'] == 1
        
        db.session.refresh(job1)
        db.session.refresh(job2)
        assert job1.is_active is False
        assert job2.is_active is True

@patch('app.tasks.job_worker.create_app')
@patch('app.tasks.job_worker.process_rss_feed')
def test_fetch_jobs_from_source_rss(mock_process, mock_create, app, db):
    mock_create.return_value = app
    mock_process.return_value = [{
        'title': 'Software Engineer',
        'company': 'TestCo',
        'link': 'http://test.com/job',
        'description': 'Great Python job.',
        'location': 'Remote',
        'pub_date': datetime.now(timezone.utc),
        'source': 'test_rss'
    }]
    
    with app.app_context():
        res = fetch_jobs_from_source('test_rss', {'type': 'rss', 'url': 'http://feed'})
        assert res['jobs_added'] == 1
        assert JobFetchLog.query.count() == 1
        assert Job.query.count() == 1

@patch('app.tasks.job_worker.create_app')
@patch('app.tasks.job_worker.fetch_jobs_from_source.delay')
@patch('time.sleep', return_value=None)
def test_fetch_all_jobs(mock_sleep, mock_delay, mock_create, app):
    mock_create.return_value = app
    with app.app_context():
        res = fetch_all_jobs()
        assert res['tasks_dispatched'] > 0
        assert mock_delay.called
