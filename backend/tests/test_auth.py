from tests.conftest import auth_headers

def test_register_success(client):
    r = client.post('/api/v1/auth/register', json={
        'email': 'newuser@example.com',
        'password': 'password123',
        'first_name': 'New',
        'last_name': 'User'
    })
    assert r.status_code == 201
    assert 'Account created successfully' in r.get_json()['message']

def test_register_duplicate_email(client, sample_user):
    r = client.post('/api/v1/auth/register', json={
        'email': 'test@example.com', # From fixture
        'password': 'password123',
        'first_name': 'Another',
        'last_name': 'User'
    })
    assert r.status_code == 409

def test_register_invalid_email(client):
    r = client.post('/api/v1/auth/register', json={
        'email': 'not-an-email',
        'password': 'password123',
        'first_name': 'New',
        'last_name': 'User'
    })
    assert r.status_code == 400

def test_register_password_too_short(client):
    r = client.post('/api/v1/auth/register', json={
        'email': 'new2@example.com',
        'password': '123',
        'first_name': 'New',
        'last_name': 'User'
    })
    assert r.status_code == 400

def test_login_success(client, sample_user):
    r = client.post('/api/v1/auth/login', json={
        'email': 'test@example.com',
        'password': 'password123'
    })
    assert r.status_code == 200
    data = r.get_json()
    assert 'access_token' in data
    assert 'refresh_token' in data
    assert data['user']['email'] == 'test@example.com'

def test_login_wrong_password(client, sample_user):
    r = client.post('/api/v1/auth/login', json={
        'email': 'test@example.com',
        'password': 'wrongpassword'
    })
    assert r.status_code == 401

def test_login_unknown_email(client):
    r = client.post('/api/v1/auth/login', json={
        'email': 'nobody@example.com',
        'password': 'password123'
    })
    assert r.status_code == 401

def test_refresh_token_success(client, sample_user):
    r = client.post('/api/v1/auth/login', json={
        'email': 'test@example.com',
        'password': 'password123'
    })
    refresh_token = r.get_json()['refresh_token']
    
    r2 = client.post('/api/v1/auth/refresh', headers={
        'Authorization': f'Bearer {refresh_token}'
    })
    assert r2.status_code == 200
    assert 'access_token' in r2.get_json()

def test_refresh_invalid_token(client):
    r = client.post('/api/v1/auth/refresh', headers={
        'Authorization': 'Bearer invalid-token'
    })
    assert r.status_code in [401, 422] # Flask-JWT-Extended returns 422 for malformed tokens

def test_get_me_success(client, sample_user):
    headers = auth_headers(client, 'test@example.com', 'password123')
    r = client.get('/api/v1/auth/profile', headers=headers)
    assert r.status_code == 200
    assert r.get_json()['user']['email'] == 'test@example.com'

def test_get_me_no_token(client):
    r = client.get('/api/v1/auth/profile')
    assert r.status_code == 401

def test_update_me_name(client, sample_user):
    headers = auth_headers(client, 'test@example.com', 'password123')
    r = client.put('/api/v1/auth/profile', headers=headers, json={
        'first_name': 'UpdatedFirst',
        'last_name': 'UpdatedLast'
    })
    assert r.status_code == 200
    r_check = client.get('/api/v1/auth/profile', headers=headers)
    assert r_check.get_json()['user']['first_name'] == 'UpdatedFirst'

def test_update_me_password(client, sample_user):
    headers = auth_headers(client, 'test@example.com', 'password123')
    # The current password is required to set a new one.
    r_bad = client.put('/api/v1/auth/profile', headers=headers, json={
        'password': 'newpassword123', 'current_password': 'wrong-password'
    })
    assert r_bad.status_code == 400

    r = client.put('/api/v1/auth/profile', headers=headers, json={
        'password': 'newpassword123', 'current_password': 'password123'
    })
    assert r.status_code == 200
    
    # Verify new password works
    r2 = client.post('/api/v1/auth/login', json={
        'email': 'test@example.com',
        'password': 'newpassword123'
    })
    assert r2.status_code == 200

def test_update_me_password_too_short(client, sample_user):
    headers = auth_headers(client, 'test@example.com', 'password123')
    r = client.put('/api/v1/auth/profile', headers=headers, json={
        'password': '123'
    })
    assert r.status_code == 400


def test_refreshed_token_works(client, sample_user):
    """Regression: refreshed tokens had an int subject and every request failed with 422."""
    login = client.post('/api/v1/auth/login', json={'email': 'test@example.com', 'password': 'password123'}).get_json()
    new = client.post('/api/v1/auth/refresh', headers={'Authorization': f"Bearer {login['refresh_token']}"})
    assert new.status_code == 200
    r = client.get('/api/v1/auth/profile', headers={'Authorization': f"Bearer {new.get_json()['access_token']}"})
    assert r.status_code == 200


def test_password_reset_flow(client, sample_user):
    from app.services import mailer
    mailer.outbox.clear()

    r = client.post('/api/v1/auth/forgot-password', json={'email': 'TEST@example.com'})
    assert r.status_code == 200
    body = mailer.outbox[-1].get_content()
    token = body.split('reset-password?token=')[1].split()[0]

    # Unknown emails get the same answer and no email.
    count = len(mailer.outbox)
    r2 = client.post('/api/v1/auth/forgot-password', json={'email': 'nobody@example.com'})
    assert r2.get_json() == r.get_json()
    assert len(mailer.outbox) == count

    assert client.post('/api/v1/auth/reset-password', json={'token': 'bad', 'password': 'newpass1234'}).status_code == 400
    ok = client.post('/api/v1/auth/reset-password', json={'token': token, 'password': 'newpass1234'})
    assert ok.status_code == 200
    # The link only works once.
    again = client.post('/api/v1/auth/reset-password', json={'token': token, 'password': 'another1234'})
    assert again.status_code == 400

    assert client.post('/api/v1/auth/login', json={'email': 'test@example.com', 'password': 'newpass1234'}).status_code == 200


def test_delete_account(client, sample_user):
    headers = auth_headers(client)
    assert client.delete('/api/v1/auth/profile', headers=headers, json={'password': 'wrong'}).status_code == 400
    assert client.delete('/api/v1/auth/profile', headers=headers, json={'password': 'password123'}).status_code == 200
    assert client.post('/api/v1/auth/login', json={'email': 'test@example.com', 'password': 'password123'}).status_code == 401


def test_bad_tokens_get_401_not_422(client):
    for header in ['Bearer garbage', 'Bearer a.b.c']:
        r = client.get('/api/v1/auth/profile', headers={'Authorization': header})
        assert r.status_code == 401
    assert client.post('/api/v1/auth/refresh', headers={'Authorization': 'Bearer nope'}).status_code == 401
