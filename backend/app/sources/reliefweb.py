"""ReliefWeb (UN OCHA) jobs, through the official v2 API.

Docs: https://apidoc.reliefweb.int/ . The API needs an approved ``appname``
(set ``RELIEFWEB_APPNAME``); requests with an unapproved name are refused.
"""
import os
from typing import Dict, List

from app.sources.base import JobSource, SourceError

API_URL = 'https://api.reliefweb.int/v2/jobs'

FIELDS = [
    'title', 'body', 'body-html', 'url', 'url_alias', 'date.created', 'date.closing',
    'source.name', 'source.shortname', 'city.name', 'country.name', 'country.iso3',
    'type.name', 'career_categories.name', 'experience.name',
]


class ReliefWebSource(JobSource):
    type_name = 'reliefweb'

    def fetch(self) -> List[Dict]:
        appname = os.getenv('RELIEFWEB_APPNAME', '').strip()
        if not appname:
            raise SourceError('RELIEFWEB_APPNAME is not set (request one at apidoc.reliefweb.int)')

        iso3 = self.params.get('country_iso3', 'uga')
        payload = {
            'filter': {'field': 'country.iso3', 'value': iso3},
            'fields': {'include': FIELDS},
            'sort': ['date.created:desc'],
            'limit': int(self.params.get('limit', 100)),
        }
        resp = self.client.post(f'{API_URL}?appname={appname}', json=payload)
        try:
            data = resp.json()
        except ValueError as exc:
            raise SourceError('ReliefWeb returned a response that is not JSON') from exc

        jobs = []
        for item in data.get('data', []):
            fields = item.get('fields', {}) or {}
            title = fields.get('title')
            link = fields.get('url_alias') or fields.get('url')
            if not title or not link:
                continue

            sources = fields.get('source') or []
            company = sources[0].get('name') if sources else None
            cities = [c.get('name') for c in (fields.get('city') or []) if c.get('name')]
            countries = [c.get('name') for c in (fields.get('country') or []) if c.get('name')]
            location = ', '.join(cities + countries[:1]) or (countries[0] if countries else None)
            dates = fields.get('date') or {}
            types = fields.get('type') or []
            categories = fields.get('career_categories') or []

            jobs.append({
                'external_id': str(item.get('id') or ''),
                'title': title,
                'company': company,
                'location': location,
                'link': link,
                'description_html': fields.get('body-html') or None,
                'description': fields.get('body') or '',
                'job_type': types[0].get('name') if types else None,
                'category': categories[0].get('name') if categories else None,
                'pub_date': dates.get('created'),
                'expiry_date': dates.get('closing'),
                'country': self.country,
            })
        return jobs
