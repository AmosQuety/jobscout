from app.models import JobFetchLog

def test_scraper_health_endpoint_success(client, admin_user, db):
    # Log in as admin
    r_login = client.post('/api/v1/auth/login', json={
        'email': admin_user.email,
        'password': 'adminpass123'
    })
    token = r_login.get_json()['access_token']
    
    # Add some fetch logs
    log1 = JobFetchLog(source='src1', status='success', jobs_found=10, jobs_added=5)
    log2 = JobFetchLog(source='src2', status='failed', error_message='Timeout')
    db.session.add_all([log1, log2])
    db.session.commit()
    
    r = client.get('/api/v1/admin/scraper-health', headers={
        'Authorization': f'Bearer {token}'
    })
    
    assert r.status_code == 200
    data = r.get_json()
    assert data['healthy'] == 1
    assert data['failing'] == 1
    logged = {row['source'] for row in data['scrapers'] if row['status'] != 'never_run'}
    assert logged == {'src1', 'src2'}
    
    # Failing should be sorted first
    assert data['scrapers'][0]['status'] == 'failed'
    assert data['scrapers'][0]['source'] == 'src2'

def test_scraper_health_endpoint_forbidden(client, sample_user):
    # Log in as normal user (not admin)
    r_login = client.post('/api/v1/auth/login', json={
        'email': sample_user.email,
        'password': 'password123'
    })
    token = r_login.get_json()['access_token']
    
    r = client.get('/api/v1/admin/scraper-health', headers={
        'Authorization': f'Bearer {token}'
    })
    
    assert r.status_code == 403
    assert 'Admin privilege required' in r.get_json()['error']


def _admin_headers(client):
    token = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'adminpass123'}).get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}


def test_moderate_job(client, admin_user, sample_job):
    h = _admin_headers(client)
    r = client.patch(f'/api/v1/admin/jobs/{sample_job.id}', headers=h, json={'is_featured': True})
    assert r.status_code == 200 and r.get_json()['job']['is_featured'] is True
    r = client.patch(f'/api/v1/admin/jobs/{sample_job.id}', headers=h, json={'is_active': False})
    assert client.get(f'/api/v1/jobs/{sample_job.id}').status_code == 404


def test_admin_overview(client, admin_user):
    data = client.get('/api/v1/admin/overview', headers=_admin_headers(client)).get_json()
    assert data['users'] == 1


def test_create_admin_cli(app, db, monkeypatch):
    monkeypatch.delenv('ADMIN_PASSWORD', raising=False)
    result = app.test_cli_runner().invoke(args=['create-admin', '--email', 'boss@example.com'])
    assert result.exit_code == 0 and 'Generated password' in result.output
    from app.models import User
    assert User.query.filter_by(email='boss@example.com').one().is_admin


def test_rate_limit_storage_comes_from_config():
    """Regression: the limiter hardcoded memory:// and ignored REDIS_URL."""
    from app.extensions import limiter
    assert limiter._storage_uri is None


def test_proxy_fix_uses_forwarded_ip():
    from app import create_app
    from config import TestingConfig
    TestingConfig.PROXY_FIX_HOPS = 1
    try:
        app = create_app('testing')
    finally:
        TestingConfig.PROXY_FIX_HOPS = 0

    @app.route('/_ip')
    def _ip():
        from flask import request
        return request.remote_addr or ''

    r = app.test_client().get('/_ip', headers={'X-Forwarded-For': '41.210.1.2'})
    assert r.get_data(as_text=True) == '41.210.1.2'
