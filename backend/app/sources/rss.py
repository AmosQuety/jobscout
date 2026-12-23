"""Generic RSS/Atom feed source.

Feeds are published by the sites so that others can read them, but we still
check robots.txt before each fetch and identify ourselves honestly.
"""
from typing import Dict, List

import feedparser

from app.sources.base import JobSource, RobotsDisallowed, SourceError


class RSSSource(JobSource):
    type_name = 'rss'

    def fetch(self) -> List[Dict]:
        urls = self.params.get('urls') or []
        if self.params.get('url'):
            urls = [self.params['url'], *urls]
        if not urls:
            raise SourceError('No feed URL configured')

        separator = self.params.get('title_company_separator')
        default_location = self.params.get('default_location')
        limit = int(self.params.get('limit', 100))

        jobs: List[Dict] = []
        seen = set()
        errors = []
        for url in urls:
            try:
                resp = self.client.get(url, check_robots=True)
            except RobotsDisallowed as exc:
                errors.append(str(exc))
                continue
            except SourceError as exc:
                errors.append(str(exc))
                continue

            feed = feedparser.parse(resp.content)
            if feed.bozo and not feed.entries:
                errors.append(f'{url} is not a readable feed')
                continue

            for entry in feed.entries:
                link = (entry.get('link') or '').strip()
                title = (entry.get('title') or '').strip()
                if not link or not title or link in seen:
                    continue
                seen.add(link)

                company = entry.get('company') or entry.get('author') or None
                if separator and separator in title and not entry.get('company'):
                    title, _, company = title.rpartition(separator)

                content = ''
                if entry.get('content'):
                    content = entry['content'][0].get('value', '')
                summary = content or entry.get('summary') or entry.get('description') or ''

                jobs.append({
                    'external_id': entry.get('id') or link,
                    'title': title,
                    'company': company,
                    'location': entry.get('location') or default_location,
                    'link': link,
                    'description_html': summary,
                    'pub_date': entry.get('published') or entry.get('updated'),
                    'category': (entry.get('tags') or [{}])[0].get('term') if entry.get('tags') else None,
                    'country': self.country,
                })
                if len(jobs) >= limit:
                    return jobs

        if not jobs and errors:
            raise SourceError('; '.join(errors)[:480])
        return jobs
