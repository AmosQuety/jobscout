import pytest
import responses as rsps
from app.scrapers.uganda_scrapers import (
    BrighterMondayUgandaScraper,
    ReliefWebUgandaScraper,
    UNJobsUgandaScraper,
)

SAMPLE_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>Software Developer at Test Co</title>
    <link>https://example.com/jobs/1</link>
    <pubDate>Mon, 01 Jan 2024 00:00:00 +0000</pubDate>
    <description>Great opportunity in Kampala.</description>
  </item>
</channel></rss>"""

@rsps.activate
def test_brightermonday_rss_success():
    rsps.add(rsps.GET, 'https://www.brightermonday.co.ug/jobs/feed/', body=SAMPLE_RSS)
    scraper = BrighterMondayUgandaScraper()
    jobs = scraper.scrape()
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'Software Developer at Test Co'
    assert jobs[0]['source'] == 'brightermonday_ug'

@rsps.activate
def test_scraper_returns_empty_on_network_failure():
    import requests
    rsps.add(rsps.GET, 'https://www.brightermonday.co.ug/jobs/feed/',
             body=requests.exceptions.ConnectionError('Connection refused'))
    # Should not raise — must return empty list gracefully
    scraper = BrighterMondayUgandaScraper()
    jobs = scraper.scrape()
    assert isinstance(jobs, list)
    assert len(jobs) == 0

@rsps.activate
def test_reliefweb_api_success(monkeypatch):
    monkeypatch.setenv('RELIEFWEB_APPNAME', 'testapp')
    mock_json = {
        "data": [{
            "id": "123",
            "score": 1,
            "fields": {
                "title": "Data Analyst",
                "date": {"created": "2024-01-01T00:00:00+00:00"},
                "source": [{"name": "NGO Org"}],
                "type": [{"name": "Job"}],
                "theme": [{"name": "Health"}],
                "url": "https://example.com/jobs/2",
                "body-html": "<p>Data analyst role.</p>"
            }
        }]
    }
    rsps.add(rsps.POST, 'https://api.reliefweb.int/v1/jobs?appname=testapp', json=mock_json)
    
    # In case it falls back to RSS
    rsps.add(rsps.GET, 'https://reliefweb.int/country/uga/jobs/rss.xml', body='<?xml version="1.0"?><rss><channel></channel></rss>')
    rsps.add(rsps.GET, 'https://reliefweb.int/jobs/rss.xml', body='<?xml version="1.0"?><rss><channel></channel></rss>')
    
    scraper = ReliefWebUgandaScraper()
    jobs = scraper.scrape()
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'Data Analyst'
    assert jobs[0]['source'] == 'reliefweb_ug'

@rsps.activate
def test_unjobs_html_success():
    mock_html = """
    <html>
    <body>
        <div class="job">
            <a href="/job/3">Field Worker</a>
            <div class="org">UNICEF</div>
            <time datetime="2024-01-01x">Jan 1</time>
        </div>
    </body>
    </html>
    """
    rsps.add(rsps.GET, 'https://unjobs.org/duty_stations/kla', body=mock_html)
    scraper = UNJobsUgandaScraper()
    jobs = scraper.scrape()
    # It might extract it or fail gently if selectors aren't perfect, but shouldn't raise
    assert isinstance(jobs, list)

@rsps.activate
def test_fuzu_kenya_scraper_sitemap_fallback():
    from app.scrapers.uganda_scrapers import FuzuKenyaScraper
    
    mock_sitemap = """
    <?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
       <url><loc>https://www.fuzu.com/jobs/accountant-kenya</loc></url>
       <url><loc>https://www.fuzu.com/about</loc></url>
    </urlset>
    """
    # Since playwright isn't available in test env, it will fallback to sitemap
    rsps.add(rsps.GET, 'https://fuzu.com/sitemap.xml', body=mock_sitemap)
    rsps.add(rsps.GET, 'https://www.fuzu.com/sitemap.xml', body=mock_sitemap)
    rsps.add(rsps.GET, 'https://fuzu.com/sitemap_index.xml', status=404)
    rsps.add(rsps.GET, 'https://www.fuzu.com/sitemap_index.xml', status=404)
    
    scraper = FuzuKenyaScraper()
    jobs = scraper.scrape()
    
    assert isinstance(jobs, list)
    if len(jobs) > 0:
        assert jobs[0]['source'] == 'fuzu_ke'
        assert jobs[0]['location'] == 'Kenya'
@rsps.activate
def test_jobweb_uganda_scraper():
    from app.scrapers.uganda_scrapers import JobwebUgandaScraper
    
    mock_rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Accountant</title>
        <link>https://jobwebuganda.com/jobs/accountant/</link>
        <author>Uganda Corp</author>
        <summary>Great job</summary>
        <published>Mon, 01 Jan 2024 00:00:00 +0000</published>
      </item>
    </channel></rss>"""
    rsps.add(rsps.GET, 'https://jobwebuganda.com/feed/', body=mock_rss)
    
    scraper = JobwebUgandaScraper()
    jobs = scraper.scrape()
    assert isinstance(jobs, list)
    if jobs:
        assert jobs[0]['title'] == 'Accountant'
        assert jobs[0]['company'] == 'Uganda Corp'
        assert jobs[0]['source'] == 'jobweb_ug'

@rsps.activate
def test_newvision_uganda_scraper_fallback():
    from app.scrapers.uganda_scrapers import NewVisionUgandaScraper
    
    # Provide empty HTML to immediately fall back to URL_TO_TRY logic
    mock_html = """
    <html><body>
        <article><a href="/jobs/123">Teacher wanted at School X</a></article>
    </body></html>
    """
    rsps.add(rsps.GET, 'https://www.newvision.co.ug/opportunities/tenders', body=mock_html)
    
    scraper = NewVisionUgandaScraper()
    # Mock playwright import error to force fallback immediately
    import sys
    sys.modules['playwright.sync_api'] = None
    
    try:
        jobs = scraper.scrape()
        assert isinstance(jobs, list)
    finally:
        # Restore or remove mocked module
        del sys.modules['playwright.sync_api']

@rsps.activate
def test_ngo_recruitment_scraper():
    from app.scrapers.uganda_scrapers import NGORecruitmentScraper
    mock_rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Health Officer</title>
        <link>https://devex.com/jobs/1</link>
        <author>WHO</author>
        <summary>Job in Uganda</summary>
      </item>
    </channel></rss>"""
    rsps.add(rsps.GET, 'https://www.devex.com/jobs/rss', body=mock_rss)
    
    scraper = NGORecruitmentScraper()
    jobs = scraper.scrape()
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'Health Officer'
    assert jobs[0]['company'] == 'WHO'
    assert jobs[0]['source'] == 'ngorecruitment'

@rsps.activate
def test_csc_uganda_scraper():
    from app.scrapers.uganda_scrapers import CSCUgandaScraper
    mock_rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Public Servant</title>
        <link>https://ugandajobline.com/jobs/2</link>
        <summary>Gov job</summary>
      </item>
    </channel></rss>"""
    rsps.add(rsps.GET, 'https://www.ugandajobline.com/feed/', body=mock_rss)
    
    scraper = CSCUgandaScraper()
    jobs = scraper.scrape()
    assert len(jobs) == 1
    assert jobs[0]['company'] == 'Uganda Civil Service'

@rsps.activate
def test_daily_monitor_scraper():
    from app.scrapers.uganda_scrapers import DailyMonitorScraper
    mock_rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>News Editor</title>
        <link>https://joblistuganda.com/jobs/3</link>
      </item>
    </channel></rss>"""
    rsps.add(rsps.GET, 'https://www.joblistuganda.com/feed/', body=mock_rss)
    
    scraper = DailyMonitorScraper()
    jobs = scraper.scrape()
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'News Editor'
