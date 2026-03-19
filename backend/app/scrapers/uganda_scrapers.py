# app/scrapers/uganda_scrapers.py - Uganda-specific job scrapers
import logging
import os
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from dateutil import parser
import feedparser

from config import WORKER_CONFIG

logger = logging.getLogger(__name__)

# Rotate through user agents to reduce blocking
_UA_INDEX = 0


class BaseJobScraper:
    """Base class for job scrapers"""

    def __init__(self, source_name: str):
        self.source_name = source_name
        self.timeout = WORKER_CONFIG['REQUEST_TIMEOUT']
        self.session = requests.Session()
        self.session.headers.update(self._browser_headers())

    def _browser_headers(self) -> dict:
        """Full browser-like headers to avoid 400/403 rejections"""
        global _UA_INDEX
        agents = WORKER_CONFIG['USER_AGENTS']
        ua = agents[_UA_INDEX % len(agents)]
        _UA_INDEX += 1
        return {
            'User-Agent': ua,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Cache-Control': 'max-age=0',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
        }

    def fetch(self, url: str, **kwargs) -> Optional[requests.Response]:
        """Fetch a URL and return the Response object, or None on failure"""
        try:
            resp = self.session.get(url, timeout=self.timeout, **kwargs)
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            logger.warning(f"Failed to fetch {url}: {e}")
            return None

    def clean_text(self, text: str) -> str:
        if not text:
            return ""
        return re.sub(r'\s+', ' ', text).strip()

    def parse_date(self, date_str: str) -> datetime:
        try:
            return parser.parse(date_str).astimezone(timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)

    def parse_relative_date(self, date_str: str) -> datetime:
        """Parse relative dates like '2 days ago'"""
        date_str = date_str.lower().strip()
        now = datetime.now(timezone.utc)
        match = re.search(r'(\d+)\s+(hour|day|week|month)s?\s+ago', date_str)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)
            deltas = {'hour': timedelta(hours=amount), 'day': timedelta(days=amount),
                      'week': timedelta(weeks=amount), 'month': timedelta(days=amount * 30)}
            return now - deltas.get(unit, timedelta(0))
        return now

    def _absolute_url(self, base_url: str, href: str) -> str:
        return urljoin(base_url, href)

    def _title_from_url(self, link: str) -> str:
        slug = link.rstrip('/').split('/')[-1]
        slug = re.sub(r'[-_]+', ' ', slug)
        slug = re.sub(r'\s+', ' ', slug).strip()
        return slug.title() if slug else 'Job Opportunity'

    def extract_jobs_from_anchor_patterns(
        self,
        soup: BeautifulSoup,
        base_url: str,
        default_location: str = 'Uganda',
        limit: int = 60,
    ) -> List[Dict]:
        """Generic fallback extraction for sites without stable CSS selectors."""
        pattern = re.compile(r'(job|vacanc|career|opportunit|recruit)', re.I)
        jobs = []
        seen: set = set()

        for anchor in soup.find_all('a', href=True):
            href = anchor.get('href', '').strip()
            if not href:
                continue

            text = self.clean_text(anchor.get_text(' '))
            combined = f"{text} {href}"
            if not pattern.search(combined):
                continue

            link = self._absolute_url(base_url, href)
            if link in seen:
                continue
            seen.add(link)

            title = text if len(text) >= 6 else self._title_from_url(link)
            jobs.append({
                'title': title,
                'company': 'N/A',
                'link': link,
                'description': '',
                'pub_date': datetime.now(timezone.utc),
                'source': self.source_name,
                'location': default_location,
            })

            if len(jobs) >= limit:
                break

        return jobs

    def _collect_sitemap_links(self, base_url: str, limit: int = 180) -> List[str]:
        """Collect links from sitemap URLs, including nested sitemap indexes."""
        sitemap_urls = [
            f"{base_url.rstrip('/')}/sitemap.xml",
            f"{base_url.rstrip('/')}/sitemap_index.xml",
            f"{base_url.rstrip('/')}/sitemap-index.xml",
        ]

        queue = list(sitemap_urls)
        visited: set = set()
        links: List[str] = []

        while queue and len(links) < limit:
            sitemap_url = queue.pop(0)
            if sitemap_url in visited:
                continue
            visited.add(sitemap_url)

            resp = self.fetch(sitemap_url)
            if not resp or not resp.content:
                continue

            xml = BeautifulSoup(resp.content, 'xml')

            for sitemap in xml.find_all('sitemap'):
                loc = sitemap.find('loc')
                if not loc or not loc.text:
                    continue
                child_url = loc.text.strip()
                if child_url and child_url not in visited:
                    queue.append(child_url)

            for url_node in xml.find_all('url'):
                loc = url_node.find('loc')
                if not loc or not loc.text:
                    continue
                link = loc.text.strip()
                if link:
                    links.append(link)
                if len(links) >= limit:
                    break

        return links[:limit]

    def scrape_sitemap_job_links(
        self,
        base_url: str,
        default_location: str = 'Uganda',
        limit: int = 60,
    ) -> List[Dict]:
        """Last-resort fallback for websites with no API/RSS and unstable HTML layouts."""
        pattern = re.compile(r'(job|vacanc|career|opportunit|recruit)', re.I)
        jobs = []
        seen: set = set()

        for link in self._collect_sitemap_links(base_url, limit=limit * 4):
            if not pattern.search(link):
                continue
            if link in seen:
                continue
            seen.add(link)

            jobs.append({
                'title': self._title_from_url(link),
                'company': 'N/A',
                'link': link,
                'description': 'Discovered from sitemap fallback.',
                'pub_date': datetime.now(timezone.utc),
                'source': self.source_name,
                'location': default_location,
            })

            if len(jobs) >= limit:
                break

        return jobs

    def scrape(self) -> List[Dict]:
        raise NotImplementedError


# ==========================================
# BRIGHTMONDAY UGANDA — RSS feed
# ==========================================

class BrighterMondayUgandaScraper(BaseJobScraper):
    """
    BrighterMonday Uganda is the largest Ugandan job board.
    Uses their RSS feed — feedparser handles HTTP directly for best
    charset/encoding detection.
    """

    RSS_URLS = [
        'https://www.brightermonday.co.ug/jobs/feed/',
        'https://www.brightermonday.co.ug/feed/',
    ]

    def __init__(self):
        super().__init__('brightermonday_ug')
        self.base_url = 'https://www.brightermonday.co.ug'

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name}...")

        # Fetch RSS bytes via requests (better headers/encoding than feedparser's own fetch)
        feed = None
        for url in self.RSS_URLS:
            resp = self.fetch(url)
            if resp and resp.content:
                result = feedparser.parse(resp.content)
                if result.entries:
                    feed = result
                    logger.info(f"RSS feed active at {url}")
                    break
            logger.debug(f"No entries at {url}")

        if not feed or not feed.entries:
            logger.warning(f"No RSS entries found for {self.source_name} — falling back to HTML")
            # Clearer debug for HTML fallback
            jobs = self._scrape_html()
            logger.info(f"Total jobs scraped from {self.source_name} (HTML): {len(jobs)}")
            return jobs

        jobs = []
        for entry in feed.entries:
            try:
                title = self.clean_text(entry.get('title', ''))
                if not title:
                    continue
                link = entry.get('link', '')
                if not link:
                    continue

                jobs.append({
                    'title': title,
                    'company': self.clean_text(entry.get('author', '')) or self._extract_company(entry.get('summary', '')),
                    'link': link,
                    'description': self.clean_text(entry.get('summary', '')),
                    'pub_date': self.parse_date(entry.get('published', '')),
                    'source': self.source_name,
                    'location': self._extract_location(title),
                })
            except Exception as e:
                logger.debug(f"Error parsing entry: {e}")

        logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
        return jobs

    def _scrape_html(self) -> List[Dict]:
        """Fallback: scrape the HTML listings page."""
        urls = [
            f"{self.base_url}/jobs",
        ]
        for url in urls:
            resp = self.fetch(url)
            if not resp:
                continue

            soup = BeautifulSoup(resp.content, 'html.parser')

            # 1. Try JSON-LD structured data (JobPosting schema)
            jobs = self._parse_jsonld(soup, url)
            if jobs:
                return jobs

            # 2. Try article/card selectors found in research
            # Target listing links directly as the primary 'card' indicator
            potential_cards = soup.find_all(['article', 'div'], class_=re.compile(r'job-card|listing|card|flex', re.I))
            if not potential_cards:
                 # If no cards found, find listing links directly
                 potential_cards = soup.find_all('a', href=re.compile(r'/listings/', re.I))
            
            for card in potential_cards[:50]:
                try:
                    # If the card is the anchor, use it
                    a = card if card.name == 'a' else card.find('a', href=True)
                    if not a or '/listings/' not in a.get('href', ''):
                        continue
                    
                    # BrighterMonday often has title in a <p> inside the link
                    title_p = a.find('p')
                    title = title_p.get_text() if title_p else (a.get('title') or a.get_text())
                    title = self.clean_text(title)
                    if not title or len(title) < 5:
                        continue
                    
                    link = a['href']
                    if not link.startswith('http'):
                        link = self.base_url + link

                    # Company is often in a specific div or next to the title
                    company_el = card.find(class_=re.compile(r'company|employer|brand', re.I)) or card.find('span', class_=re.compile(r'brand', re.I))
                    loc_el = card.find(class_=re.compile(r'location|loc|city', re.I))

                    jobs.append({
                        'title': title,
                        'company': self.clean_text(company_el.get_text()) if company_el else 'N/A',
                        'link': link,
                        'description': '',
                        'pub_date': datetime.now(timezone.utc),
                        'source': self.source_name,
                        'location': self.clean_text(loc_el.get_text()) if loc_el else 'Uganda',
                    })
                except Exception as e:
                    logger.debug(f"Error parsing BrighterMonday card: {e}")
                    continue

            if jobs:
                return jobs

            # 3. Generic anchor extraction fallback for unstable markup
            generic_jobs = self.extract_jobs_from_anchor_patterns(
                soup,
                self.base_url,
                default_location='Uganda',
                limit=40,
            )
            if generic_jobs:
                return generic_jobs

        # 4. Last resort: sitemap-based discovery for sites without API/RSS
        return self.scrape_sitemap_job_links(self.base_url, default_location='Uganda', limit=40)

    def _parse_jsonld(self, soup: 'BeautifulSoup', base_url: str) -> List[Dict]:
        """Extract JobPosting structured data from JSON-LD script tags."""
        import json
        jobs = []
        for script in soup.find_all('script', type='application/ld+json'):
            try:
                data = json.loads(script.string or '')
                # Handle both single object and array
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if item.get('@type') != 'JobPosting':
                        continue
                    title = self.clean_text(item.get('title', ''))
                    if not title:
                        continue
                    org = item.get('hiringOrganization', {})
                    company = self.clean_text(org.get('name', 'N/A')) if isinstance(org, dict) else 'N/A'
                    loc = item.get('jobLocation', {})
                    if isinstance(loc, dict):
                        addr = loc.get('address', {})
                        location = addr.get('addressLocality', '') or addr.get('addressRegion', 'Uganda')
                    else:
                        location = 'Uganda'
                    link = item.get('url', base_url)
                    jobs.append({
                        'title': title,
                        'company': company,
                        'link': link,
                        'description': self.clean_text(item.get('description', ''))[:2000],
                        'pub_date': self.parse_date(item.get('datePosted', '')),
                        'source': self.source_name,
                        'location': location,
                        'job_type': item.get('employmentType'),
                    })
            except Exception:
                continue
        return jobs

    def _extract_location(self, title: str) -> str:
        for loc in ['Kampala', 'Entebbe', 'Jinja', 'Mbarara', 'Gulu', 'Remote']:
            if loc.lower() in title.lower():
                return loc
        return 'Uganda'

    def _extract_company(self, description: str) -> str:
        match = re.search(r'at\s+([\w\s&]+?)(?:\s*[\|,\.])', description)
        if match:
            return self.clean_text(match.group(1))
        return 'N/A'


class BrighterMondayKenyaScraper(BrighterMondayUgandaScraper):
    """BrighterMonday Kenya scraper (same platform, different market)."""

    RSS_URLS = [
        'https://www.brightermonday.co.ke/jobs/feed/',
        'https://www.brightermonday.co.ke/feed/',
        'https://www.brightermonday.co.ke/job-listings/feed/',
        'https://www.brightermonday.co.ke/jobs/feed',
    ]

    def __init__(self):
        super().__init__()
        self.source_name = 'brightermonday_ke'
        self.base_url = 'https://www.brightermonday.co.ke'

    def _extract_location(self, title: str) -> str:
        for loc in ['Nairobi', 'Mombasa', 'Kisumu', 'Eldoret', 'Kenya', 'Remote']:
            if loc.lower() in title.lower():
                return loc
        return 'Kenya'


# ==========================================
# RELIEFWEB — Country-specific API/RSS scraper
# ==========================================

class ReliefWebUgandaScraper(BaseJobScraper):
    """ReliefWeb country scraper with API-first and RSS fallback strategy."""

    API_URL = 'https://api.reliefweb.int/v1/jobs'
    COUNTRY_NAME = 'Uganda'
    COUNTRY_CODE = 'uga'
    COUNTRY_ID = 114
    COUNTRY_KEYWORDS = [
        'uganda', 'kampala', 'gulu', 'mbarara', 'arua', 'entebbe', 'jinja',
        'east africa', 'eastern africa', 'great lakes',
    ]

    def __init__(self, source_name: str = 'reliefweb_ug'):
        super().__init__(source_name)
        self.reliefweb_appname = os.getenv('RELIEFWEB_APPNAME', '').strip()

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name}...")

        # Try API first when appname is configured; always keep RSS as fallback.
        jobs = self._scrape_api() or self._scrape_rss()
        logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
        return jobs

    def _scrape_api(self) -> List[Dict]:
        """POST to ReliefWeb JSON API (requires approved RELIEFWEB_APPNAME)."""
        if not self.reliefweb_appname:
            logger.info(f"RELIEFWEB_APPNAME not set; skipping API for {self.source_name}")
            return []

        country_filter = {
            'field': 'country.id' if self.COUNTRY_ID else 'country.name',
            'value': self.COUNTRY_ID or self.COUNTRY_NAME,
        }

        try:
            resp = self.session.post(
                f"{self.API_URL}?appname={self.reliefweb_appname}",
                json={
                    'filter': country_filter,
                    'fields': {
                        'include': ['title', 'body', 'date', 'source', 'url', 'city', 'type']
                    },
                    'sort': ['date:desc'],
                    'limit': 50,
                },
                timeout=self.timeout,
                headers={
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                },
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.warning(f"ReliefWeb API error for {self.source_name}: {e} — trying RSS fallback")
            return []

        jobs = []
        for item in data.get('data', []):
            fields = item.get('fields', {})
            try:
                title = self.clean_text(fields.get('title', ''))
                if not title:
                    continue

                sources = fields.get('source', [])
                company = sources[0].get('name', 'N/A') if sources else 'N/A'

                city = fields.get('city', [{}])
                location = city[0].get('name', self.COUNTRY_NAME) if city else self.COUNTRY_NAME

                date_info = fields.get('date', {})
                pub_date_str = date_info.get('created', '') if isinstance(date_info, dict) else ''
                pub_date = self.parse_date(pub_date_str) if pub_date_str else datetime.now(timezone.utc)

                link = fields.get('url', '') or f"https://reliefweb.int/job/{item.get('id', '')}"
                description = self.clean_text(
                    BeautifulSoup(fields.get('body', ''), 'html.parser').get_text()
                )[:2000]

                jobs.append({
                    'title': title,
                    'company': company,
                    'link': link,
                    'description': description,
                    'pub_date': pub_date,
                    'source': self.source_name,
                    'location': location,
                    'job_type': fields.get('type', {}).get('name') if isinstance(fields.get('type'), dict) else None,
                })
            except Exception as e:
                logger.debug(f"Error parsing ReliefWeb entry: {e}")
        return jobs

    def _scrape_rss(self) -> List[Dict]:
        """RSS fallback that supports both country feed and global feed post-filtering."""
        rss_urls = [
            (f"https://reliefweb.int/country/{self.COUNTRY_CODE}/jobs/rss.xml", False),
            ('https://reliefweb.int/jobs/rss.xml', True),
        ]

        for url, needs_filter in rss_urls:
            resp = self.fetch(url)
            if not resp or not resp.content:
                continue
            result = feedparser.parse(resp.content)
            if not result.entries:
                continue

            jobs = []
            for entry in result.entries[:60]:
                try:
                    title = self.clean_text(entry.get('title', ''))
                    link = entry.get('link', '')
                    if not title or not link:
                        continue

                    summary = self.clean_text(
                        BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                    )

                    if needs_filter:
                        tags = ' '.join(t.get('term', '') for t in entry.get('tags', [])).lower()
                        combined = f"{title} {summary} {tags}".lower()
                        if not any(kw in combined for kw in self.COUNTRY_KEYWORDS):
                            continue

                    jobs.append({
                        'title': title,
                        'company': self.clean_text(entry.get('author', '')) or 'N/A',
                        'link': link,
                        'description': summary[:2000],
                        'pub_date': self.parse_date(entry.get('published', '')),
                        'source': self.source_name,
                        'location': self.COUNTRY_NAME,
                        'job_type': None,
                    })
                except Exception as e:
                    logger.debug(f"Error parsing ReliefWeb RSS entry: {e}")

            logger.info(f"RSS fallback ({url.split('?')[0]}): {len(jobs)} {self.COUNTRY_NAME} jobs")
            return jobs

        logger.warning(f"ReliefWeb RSS fallback failed for {self.source_name}")
        return []


class ReliefWebKenyaScraper(ReliefWebUgandaScraper):
    COUNTRY_NAME = 'Kenya'
    COUNTRY_CODE = 'ken'
    COUNTRY_ID = None
    COUNTRY_KEYWORDS = [
        'kenya', 'nairobi', 'mombasa', 'kisumu', 'east africa', 'eastern africa',
    ]

    def __init__(self):
        super().__init__('reliefweb_ke')


class ReliefWebTanzaniaScraper(ReliefWebUgandaScraper):
    COUNTRY_NAME = 'Tanzania'
    COUNTRY_CODE = 'tza'
    COUNTRY_ID = None
    COUNTRY_KEYWORDS = [
        'tanzania', 'dar es salaam', 'arusha', 'dodoma', 'east africa', 'eastern africa',
    ]

    def __init__(self):
        super().__init__('reliefweb_tz')


# ==========================================
# NEW VISION UGANDA — HTML scraper
# ==========================================

class NewVisionUgandaScraper(BaseJobScraper):
    """
    New Vision Uganda newspaper job listings.
    Tries the classified/jobs section with multiple URL patterns.
    """

    URLS_TO_TRY = [
        'https://www.newvision.co.ug/opportunities/tenders',
        'https://www.newvision.co.ug/category/all-jobs',
        'https://www.newvision.co.ug/search?q=jobs'
    ]

    def __init__(self):
        super().__init__('newvision_ug')
        self.base_url = 'https://www.newvision.co.ug'
        self.session.headers.update({
            'Referer': 'https://www.google.com/',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        })

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} via Playwright...")
        try:
            from playwright.sync_api import sync_playwright
            TARGET_URL = 'https://www.newvision.co.ug/opportunities'
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(TARGET_URL, wait_until='networkidle', timeout=30000)
                try:
                    page.wait_for_selector('article, .article-card, a[href*="opportunit"]',
                                           timeout=10000)
                except Exception:
                    pass
                html = page.content()
                browser.close()

            soup = BeautifulSoup(html, 'html.parser')
            jobs = []
            seen = set()

            for a in soup.find_all('a', href=True):
                href = a.get('href', '')
                if not any(kw in href.lower() for kw in ['opportunit', 'job', 'vacanc', 'career']):
                    continue
                link = href if href.startswith('http') else f'https://www.newvision.co.ug{href}'
                if link in seen:
                    continue
                seen.add(link)

                text = self.clean_text(a.get_text(' '))
                title = text if len(text) >= 8 else self._title_from_url(link)

                jobs.append({
                    'title': title,
                    'company': self._company_from_title(title),
                    'link': link,
                    'description': '',
                    'pub_date': datetime.now(timezone.utc),
                    'source': self.source_name,
                    'location': 'Uganda',
                })
                if len(jobs) >= 40:
                    break

            logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
            return jobs

        except ImportError:
            logger.warning("Playwright not installed — falling back for newvision_ug")
            return self._scrape_html_fallback()
        except Exception as e:
            logger.error(f"Playwright error for {self.source_name}: {e}")
            return self._scrape_html_fallback()

    def _scrape_html_fallback(self) -> List[Dict]:
        """Fallback HTML scraper when Playwright is unavailable."""
        content = None
        for url in self.URLS_TO_TRY:
            resp = self.fetch(url)
            if resp:
                content = resp.content
                break

        if not content:
            logger.warning(f"All NewVision URLs failed — skipping source")
            return self.scrape_sitemap_job_links(self.base_url, default_location='Uganda', limit=40)

        soup = BeautifulSoup(content, 'html.parser')
        jobs = []

        articles = (
            soup.find_all('a', class_=re.compile(r'link-color', re.I)) or
            soup.find_all('article') or
            soup.find_all('div', class_=re.compile(r'post|article|story|card', re.I))
        )

        for article in articles:
            try:
                title_el = article.find(['h3', 'h2', 'h1', 'p']) or article
                title = self.clean_text(title_el.get_text())
                if not title or len(title) < 10:
                    continue

                link = article['href'] if article.name == 'a' else (article.find('a', href=True) or {}).get('href')
                if not link:
                    continue
                if not link.startswith('http'):
                    link = self.base_url + link

                jobs.append({
                    'title': title,
                    'company': self._company_from_title(title),
                    'link': link,
                    'description': '',
                    'pub_date': datetime.now(timezone.utc),
                    'source': self.source_name,
                    'location': 'Uganda',
                })
            except Exception as e:
                logger.debug(f"Error parsing NewVision article: {e}")

        if not jobs:
            jobs = self.scrape_sitemap_job_links(self.base_url, default_location='Uganda', limit=40)

        logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
        return jobs

    def _company_from_title(self, title: str) -> str:
        match = re.search(r'at\s+([\w\s&]+?)(?:\s*[-–—]|$)', title)
        return self.clean_text(match.group(1)) if match else 'N/A'


# ==========================================
# JOBWEB UGANDA — HTML scraper
# ==========================================

class JobwebUgandaScraper(BaseJobScraper):
    """
    Jobweb Uganda — one of Uganda's most popular job boards.
    Scrapes HTML listings from jobwebuganda.com.
    """

    BASE_URL = 'https://jobwebuganda.com'
    RSS_URL = 'https://jobwebuganda.com/feed/'
    URLS_TO_TRY = [
        'https://jobwebuganda.com/',
        'https://jobwebuganda.com/jobs/',
    ]

    def __init__(self):
        super().__init__('jobweb_ug')

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name}...")
        
        # Try RSS first
        resp = self.fetch(self.RSS_URL)
        if resp and resp.content:
            try:
                # Use b'content' to let feedparser handle potential encoding issues
                feed = feedparser.parse(resp.content)
                if not feed.entries:
                    # Fallback to URL directly
                    feed = feedparser.parse(self.RSS_URL)
                
                if feed.entries:
                    jobs = []
                    for entry in feed.entries:
                        jobs.append({
                            'title': self.clean_text(entry.get('title', '')),
                            'company': self.clean_text(entry.get('author', 'N/A')),
                            'link': entry.get('link', ''),
                            'description': self.clean_text(entry.get('summary', '')),
                            'pub_date': self.parse_date(entry.get('published', '')),
                            'source': self.source_name,
                            'location': 'Uganda',
                        })
                    logger.info(f"Scraped {len(jobs)} jobs from {self.source_name} RSS")
                    return jobs
            except Exception as e:
                logger.warning(f"Error parsing {self.source_name} RSS: {e}")

        jobs = []

        for url in self.URLS_TO_TRY:
            resp = self.fetch(url)
            if not resp:
                continue

            soup = BeautifulSoup(resp.content, 'html.parser')

            # WP Job Manager and common job board patterns
            items = (
                soup.find_all('a', href=re.compile(r'/jobs/|/vacancy/', re.I)) or
                soup.find_all('li', class_=re.compile(r'job_listing', re.I)) or
                soup.find_all('div', class_=re.compile(r'job[-_]card|job[-_]item|job[-_]post', re.I)) or
                soup.find_all('article', class_=re.compile(r'job|post', re.I))
            )

            if items:
                logger.info(f"Found {len(items)} potential job items on {url}")
                for item in items[:40]:
                    try:
                        a = item if item.name == 'a' else item.find('a', href=True)
                        if not a:
                            continue

                        title_el = item.find(['h3', 'h2', 'h4']) or a
                        title = self.clean_text(title_el.get_text())
                        if not title or len(title) < 5:
                            continue

                        link = a['href']
                        if not link.startswith('http'):
                            link = self.BASE_URL + link
                        
                        if '/jobs/' not in link and '/vacancy/' not in link:
                             continue

                        company_el = item.find(class_=re.compile(r'company|employer|org', re.I))
                        company = self.clean_text(company_el.get_text()) if company_el else 'N/A'

                        loc_el = item.find(class_=re.compile(r'location|loc|city', re.I))
                        location = self.clean_text(loc_el.get_text()) if loc_el else 'Uganda'

                        type_el = item.find(class_=re.compile(r'job[-_]type|type', re.I))
                        job_type = self.clean_text(type_el.get_text()) if type_el else None

                        date_el = item.find('time') or item.find(class_=re.compile(r'date|posted', re.I))
                        pub_date = (
                            self.parse_date(date_el.get('datetime') or date_el.get_text())
                            if date_el else datetime.now(timezone.utc)
                        )

                        jobs.append({
                            'title': title,
                            'company': company,
                            'link': link,
                            'description': '',
                            'pub_date': pub_date,
                            'source': self.source_name,
                            'location': location,
                            'job_type': job_type,
                        })
                    except Exception as e:
                        logger.debug(f"Error parsing Jobweb item: {e}")
                break  # Found items, stop trying URLs

            # Generic fallback when no recognized job-card selectors matched
            fallback_jobs = self.extract_jobs_from_anchor_patterns(
                soup,
                self.BASE_URL,
                default_location='Uganda',
                limit=40,
            )
            if fallback_jobs:
                jobs.extend(fallback_jobs)
                break

        if not jobs:
            jobs = self.scrape_sitemap_job_links(self.BASE_URL, default_location='Uganda', limit=40)

        logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
        return jobs


# ==========================================
# NGO RECRUITMENT — RSS feed
# ==========================================

class NGORecruitmentScraper(BaseJobScraper):
    """
    Devex.com — international development jobs RSS.
    Replaces defunct ngorecruitment.net and unreliable Impactpool.
    Filters to Uganda-relevant entries.
    """
    RSS_URLS = [
        'https://www.devex.com/jobs/rss',
        'https://devex.com/rss/jobs',
    ]
    UGANDA_KEYWORDS = [
        'uganda', 'kampala', 'gulu', 'mbarara', 'arua', 'entebbe',
        'east africa', 'eastern africa', 'great lakes',
    ]

    def __init__(self):
        super().__init__('ngorecruitment')

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} via Devex RSS...")
        for url in self.RSS_URLS:
            resp = self.fetch(url)
            if not resp or not resp.content:
                continue
            result = feedparser.parse(resp.content)
            if not result.entries:
                continue

            jobs = []
            for entry in result.entries[:80]:
                try:
                    title = self.clean_text(entry.get('title', ''))
                    link = entry.get('link', '')
                    if not title or not link:
                        continue
                    summary = self.clean_text(
                        BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                    )
                    combined = f"{title} {summary}".lower()
                    if not any(kw in combined for kw in self.UGANDA_KEYWORDS):
                        continue
                    jobs.append({
                        'title': title,
                        'company': self.clean_text(entry.get('author', '')) or 'N/A',
                        'link': link,
                        'description': summary[:2000],
                        'pub_date': self.parse_date(entry.get('published', '')),
                        'source': self.source_name,
                        'location': 'Uganda',
                    })
                except Exception as e:
                    logger.debug(f"Devex entry error: {e}")

            logger.info(f"Scraped {len(jobs)} Uganda jobs from Devex RSS")
            return jobs

        logger.warning("All Devex RSS URLs failed")
        return []


# ==========================================
# UN JOBS UGANDA — RSS feed
# ==========================================

class UNJobsUgandaScraper(BaseJobScraper):
    """
    UNJobs.org — aggregates UN system vacancies.
    Filters to Kampala duty station and Uganda tags.
    """

    RSS_URLS = [
        'https://unjobs.org/duty_stations/kampala.rss',
        'https://unjobs.org/tags/uganda.rss',
    ]

    def __init__(self):
        super().__init__('unjobs_ug')

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name}...")

        all_entries = []
        seen_links: set = set()

        for url in self.RSS_URLS:
            resp = self.fetch(url)
            if not resp or not resp.content:
                continue
            result = feedparser.parse(resp.content)
            for entry in result.entries:
                link = entry.get('link', '')
                if link and link not in seen_links:
                    seen_links.add(link)
                    all_entries.append(entry)

        if not all_entries:
            logger.warning(f"No UN Jobs entries found")
            return []

        jobs = []
        for entry in all_entries[:40]:
            try:
                title = self.clean_text(entry.get('title', ''))
                if not title:
                    continue

                link = entry.get('link', '')
                if not link:
                    continue

                summary_html = entry.get('summary', '')
                summary_text = self.clean_text(
                    BeautifulSoup(summary_html, 'html.parser').get_text()
                )

                # Many UN Jobs entries are "Title - Organization"
                company = 'UN Agency'
                if ' - ' in title:
                    parts = title.rsplit(' - ', 1)
                    title = parts[0].strip()
                    company = parts[1].strip()

                jobs.append({
                    'title': title,
                    'company': company,
                    'link': link,
                    'description': summary_text[:2000],
                    'pub_date': self.parse_date(entry.get('published', '')),
                    'source': self.source_name,
                    'location': 'Kampala',
                    'job_type': 'Full-time',
                })
            except Exception as e:
                logger.debug(f"Error parsing UN Jobs entry: {e}")

        logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
        return jobs


# ==========================================
# CSC UGANDA — Civil Service Commission
# ==========================================

class CSCUgandaScraper(BaseJobScraper):
    """
    UgandaJobline.com — replaces defunct csc.go.ug / psc.go.ug.
    Covers public sector, government, and civil service vacancies.
    """
    URLS_TO_TRY = [
        'https://www.ugandajobline.com/category/government-jobs/',
        'https://www.ugandajobline.com/',
        'https://ugandajobline.com/jobs/',
    ]
    RSS_URL = 'https://www.ugandajobline.com/feed/'
    BASE_URL = 'https://www.ugandajobline.com'

    def __init__(self):
        super().__init__('csc_ug')

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} (UgandaJobline)...")
        # Try RSS first (WordPress site)
        resp = self.fetch(self.RSS_URL)
        if resp and resp.content:
            feed = feedparser.parse(resp.content)
            if feed.entries:
                jobs = []
                for entry in feed.entries[:40]:
                    title = self.clean_text(entry.get('title', ''))
                    link = entry.get('link', '')
                    if not title or not link:
                        continue
                    jobs.append({
                        'title': title,
                        'company': 'Uganda Civil Service',
                        'link': link,
                        'description': self.clean_text(
                            BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                        )[:2000],
                        'pub_date': self.parse_date(entry.get('published', '')),
                        'source': self.source_name,
                        'location': 'Uganda',
                        'job_type': 'Full-time',
                    })
                logger.info(f"Scraped {len(jobs)} jobs from {self.source_name} RSS")
                return jobs

        # Fallback to HTML
        for url in self.URLS_TO_TRY:
            resp = self.fetch(url)
            if not resp:
                continue
            soup = BeautifulSoup(resp.content, 'html.parser')
            jobs = self.extract_jobs_from_anchor_patterns(
                soup, self.BASE_URL, default_location='Uganda', limit=40
            )
            if jobs:
                logger.info(f"Scraped {len(jobs)} jobs from {self.source_name} HTML")
                return jobs

        return self.scrape_sitemap_job_links(self.BASE_URL, default_location='Uganda', limit=30)


# ==========================================
# DAILY MONITOR UGANDA — HTML scraper
# ==========================================

class DailyMonitorScraper(BaseJobScraper):
    """
    JoblistUganda.com — replaces defunct Daily Monitor and unreliable DevNetJobs.
    Active Uganda job board with a working WordPress RSS feed.
    """
    RSS_URLS = [
        'https://www.joblistuganda.com/feed/',
        'https://joblistuganda.com/feed/',
        'https://www.joblistuganda.com/jobs/feed/',
    ]
    BASE_URL = 'https://www.joblistuganda.com'

    def __init__(self):
        super().__init__('dailymonitor_ug')

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} (JoblistUganda)...")
        for url in self.RSS_URLS:
            resp = self.fetch(url)
            if not resp or not resp.content:
                continue
            feed = feedparser.parse(resp.content)
            if not feed.entries:
                continue
            jobs = []
            for entry in feed.entries[:50]:
                try:
                    title = self.clean_text(entry.get('title', ''))
                    link = entry.get('link', '')
                    if not title or not link:
                        continue
                    summary = self.clean_text(
                        BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()
                    )
                    company_match = re.search(r'at\s+([\w\s&]+?)(?:\s*[-–,]|$)', title, re.I)
                    company = self.clean_text(company_match.group(1)) if company_match else 'N/A'
                    jobs.append({
                        'title': title,
                        'company': company,
                        'link': link,
                        'description': summary[:2000],
                        'pub_date': self.parse_date(entry.get('published', '')),
                        'source': self.source_name,
                        'location': 'Uganda',
                    })
                except Exception as e:
                    logger.debug(f"JoblistUganda entry error: {e}")
            logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
            return jobs

        logger.warning(f"All JoblistUganda URLs failed for {self.source_name}")
        return self.scrape_sitemap_job_links(self.BASE_URL, default_location='Uganda', limit=30)


# ==========================================
# MYJOBS UGANDA — HTML scraper
# ==========================================

class MyjobsUgandaScraper(BaseJobScraper):
    """
    Fuzu Uganda — React SPA, requires Playwright for rendering.
    Replaces the defunct myjobs.co.ug domain.
    Falls back to sitemap discovery if Playwright is not installed.
    """
    URL = 'https://fuzu.com/jobs?country=ug'

    def __init__(self):
        super().__init__('myjobs_ug')
        self.base_url = 'https://fuzu.com'
        self.default_location = 'Uganda'

    def scrape(self) -> List[Dict]:
        logger.info(f"Scraping {self.source_name} via Playwright...")
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page()
                page.set_extra_http_headers({'Accept-Language': 'en-US,en;q=0.9'})
                page.goto(self.URL, wait_until='networkidle', timeout=30000)
                # Wait for job cards to appear
                try:
                    page.wait_for_selector('[class*="job"], article, [data-testid*="job"]',
                                           timeout=10000)
                except Exception:
                    pass
                html = page.content()
                browser.close()

            soup = BeautifulSoup(html, 'html.parser')
            jobs = []
            seen = set()

            for a in soup.find_all('a', href=True):
                href = a.get('href', '')
                if '/jobs/' not in href:
                    continue
                link = href if href.startswith('http') else f'https://fuzu.com{href}'
                if link in seen:
                    continue
                seen.add(link)

                title_el = a.find(['h2', 'h3', 'h4', 'p', 'span'])
                title = self.clean_text(title_el.get_text()) if title_el else self._title_from_url(link)
                if not title or len(title) < 5:
                    continue

                jobs.append({
                    'title': title,
                    'company': 'N/A',
                    'link': link,
                    'description': '',
                    'pub_date': datetime.now(timezone.utc),
                    'source': self.source_name,
                    'location': self.default_location,
                })
                if len(jobs) >= 40:
                    break

            logger.info(f"Scraped {len(jobs)} jobs from {self.source_name}")
            return jobs

        except ImportError:
            logger.warning("Playwright not installed — falling back to sitemap for myjobs_ug")
            return self.scrape_sitemap_job_links(self.base_url, default_location='Uganda', limit=30)
        except Exception as e:
            logger.error(f"Playwright error for {self.source_name}: {e}")
            return []


class FuzuKenyaScraper(MyjobsUgandaScraper):
    """Fuzu Kenya variant for multi-country expansion."""
    URL = 'https://fuzu.com/jobs?country=ke'

    def __init__(self):
        super().__init__()
        self.source_name = 'fuzu_ke'
        self.default_location = 'Kenya'


# ==========================================
# SCRAPER FACTORY
# ==========================================

_SCRAPERS = {
    'brightermonday_ug': BrighterMondayUgandaScraper,
    'brightermonday_ke': BrighterMondayKenyaScraper,
    'reliefweb_ug':      ReliefWebUgandaScraper,
    'reliefweb_ke':      ReliefWebKenyaScraper,
    'reliefweb_tz':      ReliefWebTanzaniaScraper,
    'newvision_ug':      NewVisionUgandaScraper,
    'jobweb_ug':         JobwebUgandaScraper,
    'ngorecruitment':    NGORecruitmentScraper,
    'unjobs_ug':         UNJobsUgandaScraper,
    'csc_ug':            CSCUgandaScraper,
    'dailymonitor_ug':   DailyMonitorScraper,
    'myjobs_ug':         MyjobsUgandaScraper,
    'fuzu_ke':           FuzuKenyaScraper,
}


def get_scraper(source_name: str) -> Optional[BaseJobScraper]:
    cls = _SCRAPERS.get(source_name)
    if cls:
        return cls()
    logger.warning(f"No scraper found for source: {source_name}")
    return None
