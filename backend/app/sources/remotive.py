"""Remotive public remote-jobs API.

Terms (https://github.com/remotive-com/remote-jobs-api): link back to the
Remotive job page and name Remotive as the source, fetch at most a few times a
day, and don't use the jobs to collect signups or emails. This source is off by
default for that reason, and its jobs are left out of email alerts.
"""
from typing import Dict, List

from app.sources.base import JobSource, SourceError

API_URL = 'https://remotive.com/api/remote-jobs'


class RemotiveSource(JobSource):
    type_name = 'remotive'

    def fetch(self) -> List[Dict]:
        params = {}
        if self.params.get('category'):
            params['category'] = self.params['category']
        if self.params.get('search'):
            params['search'] = self.params['search']
        resp = self.client.get(API_URL, params=params)
        try:
            data = resp.json()
        except ValueError as exc:
            raise SourceError('Remotive returned a response that is not JSON') from exc

        jobs = []
        for item in data.get('jobs', []):
            if not item.get('url') or not item.get('title'):
                continue
            jobs.append({
                'external_id': str(item.get('id', '')),
                'title': item['title'],
                'company': item.get('company_name'),
                'location': item.get('candidate_required_location') or 'Remote',
                'link': item['url'],
                'description_html': item.get('description'),
                'job_type': item.get('job_type'),
                'category': item.get('category'),
                'salary': item.get('salary') or None,
                'pub_date': item.get('publication_date'),
                'is_remote': True,
                'remote_scope': item.get('candidate_required_location') or '',
                'country': None,
            })
        return jobs
