import json

import pytest
import responses as rsps

from app.sources import PoliteClient, SourceError, build_source
from app.sources.base import PoliteClient as _PC

SAMPLE_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>Programme Officer - UNICEF</title>
    <link>https://unjobs.org/vacancies/1</link>
    <pubDate>Mon, 21 Dec 2026 08:00:00 +0000</pubDate>
    <description>&lt;p&gt;Lead programmes in Kampala.&lt;/p&gt;</description>
  </item>
  <item>
    <title>Driver - WFP</title>
    <link>https://unjobs.org/vacancies/2</link>
    <pubDate>Tue, 22 Dec 2026 08:00:00 +0000</pubDate>
    <description>Drive.</description>
  </item>
</channel></rss>"""


@pytest.fixture(autouse=True)
def _clear_robots_cache():
    _PC._robots_cache.clear()
    yield
    _PC._robots_cache.clear()


@pytest.fixture
def client():
    return PoliteClient(min_delay=0)


def make(name, cfg, client):
    return build_source(name, cfg, client=client)


@rsps.activate
def test_rss_source_parses_and_splits_company(client):
    rsps.add(rsps.GET, 'https://unjobs.org/robots.txt', body='User-agent: *\nAllow: /\n')
    rsps.add(rsps.GET, 'https://unjobs.org/feed.rss', body=SAMPLE_RSS)
    src = make('unjobs_ug', {'type': 'rss', 'country': 'UG', 'params': {
        'urls': ['https://unjobs.org/feed.rss'], 'title_company_separator': ' - ',
        'default_location': 'Kampala, Uganda'}}, client)
    jobs = src.fetch()
    assert len(jobs) == 2
    assert jobs[0]['title'] == 'Programme Officer'
    assert jobs[0]['company'] == 'UNICEF'
    assert jobs[0]['location'] == 'Kampala, Uganda'
    assert jobs[0]['country'] == 'UG'
    # The UA is honest about who we are.
    assert 'JobScoutBot' in rsps.calls[-1].request.headers['User-Agent']


@rsps.activate
def test_rss_source_respects_robots(client):
    rsps.add(rsps.GET, 'https://example.org/robots.txt', body='User-agent: *\nDisallow: /\n')
    src = make('x', {'type': 'rss', 'params': {'urls': ['https://example.org/feed']}}, client)
    with pytest.raises(SourceError, match='robots.txt'):
        src.fetch()
    assert all('feed' not in c.request.url for c in rsps.calls)


@rsps.activate
def test_rss_missing_robots_means_allowed(client):
    rsps.add(rsps.GET, 'https://example.org/robots.txt', status=404)
    rsps.add(rsps.GET, 'https://example.org/feed', body=SAMPLE_RSS)
    src = make('x', {'type': 'rss', 'params': {'urls': ['https://example.org/feed']}}, client)
    assert len(src.fetch()) == 2


@rsps.activate
def test_rss_network_failure_raises_source_error(client):
    import requests
    rsps.add(rsps.GET, 'https://example.org/robots.txt', status=404)
    rsps.add(rsps.GET, 'https://example.org/feed', body=requests.ConnectionError('down'))
    src = make('x', {'type': 'rss', 'params': {'urls': ['https://example.org/feed']}}, client)
    with pytest.raises(SourceError):
        src.fetch()


@rsps.activate
def test_client_retries_temporary_errors(client):
    rsps.add(rsps.GET, 'https://api.example.org/x', status=503)
    rsps.add(rsps.GET, 'https://api.example.org/x', json={'ok': True})
    assert client.get('https://api.example.org/x').json() == {'ok': True}
    assert len(rsps.calls) == 2


@rsps.activate
def test_client_does_not_retry_404(client):
    rsps.add(rsps.GET, 'https://api.example.org/x', status=404)
    with pytest.raises(SourceError, match='HTTP 404'):
        client.get('https://api.example.org/x')
    assert len(rsps.calls) == 1


def test_reliefweb_needs_appname(monkeypatch, client):
    monkeypatch.delenv('RELIEFWEB_APPNAME', raising=False)
    src = make('reliefweb_ug', {'type': 'reliefweb', 'country': 'UG', 'params': {'country_iso3': 'uga'}}, client)
    with pytest.raises(SourceError, match='RELIEFWEB_APPNAME'):
        src.fetch()


@rsps.activate
def test_reliefweb_v2(monkeypatch, client):
    monkeypatch.setenv('RELIEFWEB_APPNAME', 'jobscout-test')
    rsps.add(rsps.POST, 'https://api.reliefweb.int/v2/jobs?appname=jobscout-test', json={'data': [{
        'id': 42,
        'fields': {
            'title': 'WASH Officer',
            'url_alias': 'https://reliefweb.int/job/42/wash-officer',
            'body-html': '<p>Water and sanitation.</p>',
            'date': {'created': '2026-12-20T00:00:00+00:00', 'closing': '2027-01-15T00:00:00+00:00'},
            'source': [{'name': 'World Vision'}],
            'city': [{'name': 'Gulu'}],
            'country': [{'name': 'Uganda', 'iso3': 'uga'}],
            'type': [{'name': 'Job'}],
            'career_categories': [{'name': 'Program/Project Management'}],
        },
    }]})
    src = make('reliefweb_ug', {'type': 'reliefweb', 'country': 'UG', 'params': {'country_iso3': 'uga'}}, client)
    jobs = src.fetch()
    body = json.loads(rsps.calls[0].request.body)
    assert body['filter'] == {'field': 'country.iso3', 'value': 'uga'}
    assert jobs[0]['company'] == 'World Vision'
    assert jobs[0]['location'] == 'Gulu, Uganda'
    assert jobs[0]['expiry_date'].startswith('2027-01-15')
    assert jobs[0]['link'].endswith('/wash-officer')


@rsps.activate
def test_remotive(client):
    rsps.add(rsps.GET, 'https://remotive.com/api/remote-jobs', json={'jobs': [{
        'id': 1, 'url': 'https://remotive.com/remote-jobs/dev/1', 'title': 'Backend Developer',
        'company_name': 'Acme', 'job_type': 'full_time', 'publication_date': '2026-12-20T10:00:00',
        'candidate_required_location': 'Worldwide', 'description': '<p>Go</p>', 'salary': '$50k',
    }]})
    jobs = make('remotive', {'type': 'remotive', 'params': {}}, client).fetch()
    assert jobs[0]['is_remote'] is True
    assert jobs[0]['remote_scope'] == 'Worldwide'
    assert jobs[0]['salary'] == '$50k'


@rsps.activate
def test_greenhouse(client):
    rsps.add(rsps.GET, 'https://boards-api.greenhouse.io/v1/boards/acme/jobs', json={'jobs': [{
        'id': 7, 'title': 'Data Engineer', 'absolute_url': 'https://boards.greenhouse.io/acme/jobs/7',
        'location': {'name': 'Kampala'}, 'content': '&lt;p&gt;Pipelines&lt;/p&gt;',
        'updated_at': '2026-12-21T00:00:00Z', 'departments': [{'name': 'Data'}],
    }]})
    jobs = make('greenhouse_acme', {'type': 'greenhouse', 'country': 'UG', 'params': {'board': 'acme'}}, client).fetch()
    assert jobs[0]['description_html'] == '<p>Pipelines</p>'
    assert jobs[0]['category'] == 'Data'
    assert 'content=true' in rsps.calls[0].request.url


@rsps.activate
def test_lever(client):
    rsps.add(rsps.GET, 'https://api.lever.co/v0/postings/acme', json=[{
        'id': 'abc', 'text': 'Product Designer', 'hostedUrl': 'https://jobs.lever.co/acme/abc',
        'createdAt': 1766300000000, 'categories': {'location': 'Remote', 'commitment': 'Contract', 'team': 'Design'},
        'descriptionPlain': 'Design things', 'workplaceType': 'remote',
    }])
    jobs = make('lever_acme', {'type': 'lever', 'params': {'company': 'acme'}}, client).fetch()
    assert jobs[0]['is_remote'] is True
    assert jobs[0]['job_type'] == 'Contract'
    assert jobs[0]['pub_date'].year == 2025


def test_unknown_type_returns_none():
    assert build_source('x', {'type': 'nope'}) is None
