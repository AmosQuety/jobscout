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
