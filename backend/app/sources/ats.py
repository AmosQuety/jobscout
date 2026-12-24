"""Company career boards hosted on Greenhouse and Lever.

Both services publish official, unauthenticated JSON APIs for exactly this
use: showing a company's open roles on other sites.

* Greenhouse: https://developers.greenhouse.io/job-board.html
* Lever:      https://github.com/lever/postings-api
"""
from datetime import datetime, timezone
from typing import Dict, List

from app.sources.base import JobSource, SourceError


class GreenhouseSource(JobSource):
    type_name = 'greenhouse'

    def fetch(self) -> List[Dict]:
        board = self.params.get('board')
        if not board:
            raise SourceError('Greenhouse board slug is missing')
        resp = self.client.get(
            f'https://boards-api.greenhouse.io/v1/boards/{board}/jobs',
            params={'content': 'true'},
        )
        try:
            data = resp.json()
        except ValueError as exc:
            raise SourceError('Greenhouse returned a response that is not JSON') from exc

        jobs = []
        for item in data.get('jobs', []):
            if not item.get('absolute_url') or not item.get('title'):
                continue
            departments = item.get('departments') or []
            jobs.append({
                'external_id': str(item.get('id', '')),
                'title': item['title'],
                'company': self.params.get('company_name') or board,
                'location': (item.get('location') or {}).get('name'),
                'link': item['absolute_url'],
                # Greenhouse HTML-escapes the content field.
                'description_html': _unescape(item.get('content') or ''),
                'category': departments[0].get('name') if departments else None,
                'pub_date': item.get('updated_at'),
                'country': self.country,
            })
        return jobs


class LeverSource(JobSource):
    type_name = 'lever'

    def fetch(self) -> List[Dict]:
        company = self.params.get('company')
        if not company:
            raise SourceError('Lever company slug is missing')
        resp = self.client.get(
            f'https://api.lever.co/v0/postings/{company}', params={'mode': 'json'},
        )
        try:
            data = resp.json()
        except ValueError as exc:
            raise SourceError('Lever returned a response that is not JSON') from exc
        if not isinstance(data, list):
            raise SourceError('Lever returned an unexpected response')

        jobs = []
        for item in data:
            if not item.get('hostedUrl') or not item.get('text'):
                continue
            cats = item.get('categories') or {}
            created = item.get('createdAt')
            pub_date = (
                datetime.fromtimestamp(created / 1000, tz=timezone.utc)
                if isinstance(created, (int, float)) else None
            )
            workplace = (item.get('workplaceType') or '').lower()
            jobs.append({
                'external_id': item.get('id'),
                'title': item['text'],
                'company': self.params.get('company_name') or company,
                'location': cats.get('location'),
                'link': item['hostedUrl'],
                'description_html': item.get('description') or '',
                'description': item.get('descriptionPlain') or '',
                'job_type': cats.get('commitment'),
                'category': cats.get('team') or cats.get('department'),
                'pub_date': pub_date,
                'is_remote': True if workplace == 'remote' else None,
                'country': self.country,
            })
        return jobs


def _unescape(text: str) -> str:
    import html
    return html.unescape(text)
