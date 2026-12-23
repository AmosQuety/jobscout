"""Shared plumbing for job sources.

A source turns one external API or feed into a list of plain job dicts.
All network access goes through :class:`PoliteClient`, which

* sends an honest User-Agent that names JobScout and how to reach you,
* respects each site's robots.txt for anything that is not an official API,
* retries temporary failures with backoff, and
* waits a little between requests to the same host.
"""
import logging
import time
from typing import Dict, List, Optional
from urllib import robotparser
from urllib.parse import urlparse

import requests
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from config import WORKER_CONFIG

logger = logging.getLogger(__name__)


class SourceError(Exception):
    """A source could not be read. The message is safe to store in logs."""


class RobotsDisallowed(SourceError):
    """robots.txt asks crawlers like ours to stay away from this URL."""


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
        return True
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code in (429, 500, 502, 503, 504)
    return False


class PoliteClient:
    """A small requests wrapper used by every source."""

    _robots_cache: Dict[str, Optional[robotparser.RobotFileParser]] = {}

    def __init__(self, timeout: Optional[int] = None, min_delay: float = 1.0):
        self.timeout = timeout or WORKER_CONFIG['REQUEST_TIMEOUT']
        self.user_agent = WORKER_CONFIG['USER_AGENT']
        self.min_delay = min_delay
        self._last_request: Dict[str, float] = {}
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.user_agent,
            'Accept': 'application/json, application/rss+xml, application/xml;q=0.9, */*;q=0.5',
        })

    # ── robots.txt ──────────────────────────────────────────
    def allowed_by_robots(self, url: str) -> bool:
        parsed = urlparse(url)
        root = f'{parsed.scheme}://{parsed.netloc}'
        if root not in self._robots_cache:
            parser = robotparser.RobotFileParser()
            try:
                resp = self.session.get(f'{root}/robots.txt', timeout=10)
                if resp.status_code >= 400:
                    # No robots.txt (or not readable): crawling is allowed.
                    parser = None
                else:
                    parser.parse(resp.text.splitlines())
            except requests.RequestException:
                parser = None
            self._robots_cache[root] = parser
        parser = self._robots_cache[root]
        return True if parser is None else parser.can_fetch(self.user_agent, url)

    # ── requests ────────────────────────────────────────────
    def _throttle(self, url: str):
        host = urlparse(url).netloc
        last = self._last_request.get(host)
        if last is not None:
            wait = self.min_delay - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request[host] = time.monotonic()

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception(_is_retryable),
    )
    def _send(self, method: str, url: str, **kwargs) -> requests.Response:
        self._throttle(url)
        resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        resp.raise_for_status()
        return resp

    def request(self, method: str, url: str, check_robots: bool = False, **kwargs) -> requests.Response:
        if check_robots and not self.allowed_by_robots(url):
            raise RobotsDisallowed(f'robots.txt disallows {url}')
        try:
            return self._send(method, url, **kwargs)
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else '?'
            raise SourceError(f'HTTP {status} from {urlparse(url).netloc}') from exc
        except requests.RequestException as exc:
            raise SourceError(f'{type(exc).__name__} contacting {urlparse(url).netloc}') from exc

    def get(self, url: str, **kwargs) -> requests.Response:
        return self.request('GET', url, **kwargs)

    def post(self, url: str, **kwargs) -> requests.Response:
        return self.request('POST', url, **kwargs)


class JobSource:
    """Base class. Subclasses implement :meth:`fetch`."""

    type_name = 'base'

    def __init__(self, name: str, config: dict, client: Optional[PoliteClient] = None):
        self.name = name
        self.config = config
        self.params = config.get('params', {}) or {}
        self.country = config.get('country')
        self.client = client or PoliteClient()

    def fetch(self) -> List[Dict]:
        """Return raw job dicts with at least ``title`` and ``link``.

        Optional keys: company, location, description (plain text),
        description_html, job_type, pub_date, expiry_date, country,
        is_remote, category, salary, external_id.
        Raise :class:`SourceError` when the source can't be read at all.
        """
        raise NotImplementedError
