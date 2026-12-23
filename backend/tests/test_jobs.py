from tests.conftest import auth_headers

def test_get_jobs_list(client, sample_job):
    r = client.get('/api/v1/jobs')
    assert r.status_code == 200
    data = r.get_json()
    assert 'jobs' in data
    assert 'pagination' in data
    assert data['pagination']['total'] == 1
    assert data['pagination']['pages'] == 1
    assert len(data['jobs']) == 1
    assert data['jobs'][0]['title'] == 'Software Developer'

def test_get_jobs_search_filter(client, sample_job):
    r1 = client.get('/api/v1/jobs?search=developer')
    assert r1.status_code == 200
    assert len(r1.get_json()['jobs']) == 1
    
    r2 = client.get('/api/v1/jobs?search=nurse')
    assert r2.status_code == 200
    assert len(r2.get_json()['jobs']) == 0

def test_get_jobs_country_filter(client, sample_job):
    r1 = client.get('/api/v1/jobs?country=UG')
    assert r1.status_code == 200
    assert len(r1.get_json()['jobs']) == 1
    
    r2 = client.get('/api/v1/jobs?country=KE')
    assert r2.status_code == 200
    assert len(r2.get_json()['jobs']) == 0

def test_get_jobs_pagination(client, sample_job):
    r = client.get('/api/v1/jobs?per_page=5')
    assert r.status_code == 200
    assert r.get_json()['pagination']['current_page'] == 1
    assert r.get_json()['pagination']['per_page'] == 5

def test_get_single_job(client, sample_job):
    r = client.get(f'/api/v1/jobs/{sample_job.id}')
    assert r.status_code == 200
    data = r.get_json()
    assert data['id'] == sample_job.id
    # Ensure view_count is incremented
    r2 = client.get(f'/api/v1/jobs/{sample_job.id}')
    assert r2.get_json()['view_count'] > 0

def test_get_single_job_404(client):
    r = client.get('/api/v1/jobs/9999999')
    assert r.status_code == 404

def test_save_job(client, sample_user, sample_job):
    headers = auth_headers(client, 'test@example.com', 'password123')
    r = client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=headers)
    assert r.status_code == 201
    assert 'Job saved successfully' in r.get_json()['message']

def test_save_job_duplicate(client, sample_user, sample_job):
    headers = auth_headers(client, 'test@example.com', 'password123')
    client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=headers)
    
    r = client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=headers)
    assert r.status_code == 409
    assert 'already saved' in r.get_json()['error']

def test_unsave_job(client, sample_user, sample_job):
    headers = auth_headers(client, 'test@example.com', 'password123')
    client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=headers)
    
    r = client.delete(f'/api/v1/jobs/{sample_job.id}/unsave', headers=headers)
    assert r.status_code == 200

def test_get_saved_jobs(client, sample_user, sample_job):
    headers = auth_headers(client, 'test@example.com', 'password123')
    client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=headers)
    
    r = client.get('/api/v1/jobs/saved', headers=headers)
    assert r.status_code == 200
    data = r.get_json()
    assert len(data['saved_jobs']) == 1
    assert data['saved_jobs'][0]['job']['title'] == 'Software Developer'

def test_apply_job(client, sample_user, sample_job):
    headers = auth_headers(client, 'test@example.com', 'password123')
    r = client.post(f'/api/v1/jobs/{sample_job.id}/apply', headers=headers)
    assert r.status_code == 201
    
    r_check = client.get(f'/api/v1/jobs/{sample_job.id}')
    assert r_check.get_json()['application_count'] > 0

def test_get_job_stats(client, sample_job):
    r = client.get('/api/v1/jobs/stats')
    assert r.status_code == 200
    data = r.get_json()
    assert data['total_jobs'] == 1
    assert 'by_source' in data
    assert 'by_country' in data
    # by_source is a list of dicts: [{"source": "brightermonday_ug", "count": 1}]
    source_stats = {s['source']: s['count'] for s in data['by_source']}
    assert source_stats.get('brightermonday_ug', 0) == 1


# ── Added with the v2 upgrade ───────────────────────────────

def _job(db, **kw):
    from datetime import datetime, timedelta, timezone
    from app.models import Job
    now = datetime.now(timezone.utc)
    defaults = dict(source='unjobs_ug', country='UG', pub_date=now, expiry_date=now + timedelta(days=30))
    defaults.update(kw)
    job = Job(**defaults)
    db.session.add(job)
    db.session.commit()
    return job


def test_multi_word_search_and_remote_filter(client, db):
    _job(db, title='Senior Python Developer', company='Outbox', link='https://a.example/1')
    _job(db, title='Python Teacher', company='School', link='https://a.example/2')
    _job(db, title='Remote Data Analyst', location='Remote', is_remote=True, country=None, link='https://a.example/3')
    r = client.get('/api/v1/jobs?search=python developer').get_json()
    assert [j['title'] for j in r['jobs']] == ['Senior Python Developer']
    r = client.get('/api/v1/jobs?remote=true').get_json()
    assert [j['title'] for j in r['jobs']] == ['Remote Data Analyst']


def test_expired_jobs_hidden(client, db):
    from datetime import datetime, timedelta, timezone
    _job(db, title='Closed', link='https://a.example/9', expiry_date=datetime.now(timezone.utc) - timedelta(days=1))
    assert client.get('/api/v1/jobs').get_json()['jobs'] == []


def test_list_returns_short_descriptions(client, db):
    _job(db, title='Long', link='https://a.example/10', description='word ' * 200)
    job = client.get('/api/v1/jobs').get_json()['jobs'][0]
    assert len(job['description']) <= 301
    assert job['source_label'] == 'UN Jobs'
    full = client.get(f"/api/v1/jobs/{job['id']}").get_json()
    assert len(full['description']) > 900


def test_facets_and_sources(client, db):
    _job(db, title='A', link='https://a.example/11', job_type='Full-time')
    _job(db, title='B', link='https://a.example/12', job_type='Contract', country='KE', source='reliefweb_ke')
    facets = client.get('/api/v1/jobs/facets').get_json()
    assert facets['total'] == 2
    assert {c['value'] for c in facets['countries']} == {'UG', 'KE'}
    assert {t['value'] for t in facets['job_types']} == {'Full-time', 'Contract'}
    sources = client.get('/api/v1/jobs/sources').get_json()['sources']
    assert any(s['source'] == 'reliefweb_ke' and s['active_jobs'] == 1 for s in sources)


def test_invalid_sort_rejected(client):
    assert client.get('/api/v1/jobs?sort_by=password').status_code == 400


def test_application_lifecycle(client, sample_user, sample_job):
    h = auth_headers(client)
    r = client.post(f'/api/v1/jobs/{sample_job.id}/apply', headers=h, json={'notes': 'sent CV'})
    assert r.status_code == 201
    app_id = r.get_json()['application']['id']

    detail = client.get(f'/api/v1/jobs/{sample_job.id}', headers=h).get_json()
    assert detail['is_applied'] and detail['application_id'] == app_id

    r = client.put(f'/api/v1/jobs/applications/{app_id}', headers=h, json={'status': 'interviewing'})
    assert r.get_json()['application']['status'] == 'interviewing'
    assert client.put(f'/api/v1/jobs/applications/{app_id}', headers=h, json={'status': 'bogus'}).status_code == 400

    listing = client.get('/api/v1/jobs/applications', headers=h).get_json()
    assert listing['status_counts'] == {'interviewing': 1}

    assert client.delete(f'/api/v1/jobs/applications/{app_id}', headers=h).status_code == 200
    assert client.get('/api/v1/jobs/applications', headers=h).get_json()['applications'] == []


def test_saved_ids_and_notes(client, sample_user, sample_job):
    h = auth_headers(client)
    client.post(f'/api/v1/jobs/{sample_job.id}/save', headers=h)
    assert client.get('/api/v1/jobs/saved/ids', headers=h).get_json()['job_ids'] == [sample_job.id]
    r = client.put(f'/api/v1/jobs/{sample_job.id}/save', headers=h, json={'notes': 'follow up Friday'})
    assert r.get_json()['saved_job']['notes'] == 'follow up Friday'


def test_similar_jobs(client, db):
    a = _job(db, title='Finance Officer', company='DFCU', link='https://a.example/20')
    _job(db, title='Finance Manager', company='Stanbic', link='https://a.example/21')
    _job(db, title='Driver', company='WFP', link='https://a.example/22')
    titles = [j['title'] for j in client.get(f'/api/v1/jobs/{a.id}/similar').get_json()['jobs']]
    assert titles == ['Finance Manager']


def test_stats(client, db):
    _job(db, title='A', link='https://a.example/30', company='X')
    data = client.get('/api/v1/jobs/stats').get_json()
    assert data['total_jobs'] == 1 and data['companies'] == 1
