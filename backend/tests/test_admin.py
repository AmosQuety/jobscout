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
    assert data['total'] == 2
    assert data['healthy'] == 1
    assert data['failing'] == 1
    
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
