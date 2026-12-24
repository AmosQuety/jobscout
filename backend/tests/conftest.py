import pytest
from app import create_app
from app.models import db as _db, User, Job
from datetime import datetime, timezone

@pytest.fixture(scope='session')
def app():
    app = create_app('testing')
    with app.app_context():
        _db.create_all()
        yield app
        _db.drop_all()

@pytest.fixture(scope='function')
def db(app):
    with app.app_context():
        yield _db
        _db.session.rollback()
        for table in reversed(_db.metadata.sorted_tables):
            _db.session.execute(table.delete())
        _db.session.commit()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def sample_user(db):
    user = User(email='test@example.com', first_name='Test', last_name='User')
    user.set_password('password123')
    db.session.add(user)
    db.session.commit()
    return user

@pytest.fixture
def admin_user(db):
    user = User(email='admin@example.com', first_name='Admin',
                last_name='User', is_admin=True)
    user.set_password('adminpass123')
    db.session.add(user)
    db.session.commit()
    return user

@pytest.fixture
def sample_job(db):
    job = Job(
        title='Software Developer',
        company='Test Corp',
        location='Kampala',
        link='https://example.com/jobs/1',
        source='brightermonday_ug',
        country='UG',
        description='A great job',
        pub_date=datetime.now(timezone.utc),
    )
    db.session.add(job)
    db.session.commit()
    return job

def auth_headers(client, email='test@example.com', password='password123'):
    """Helper: log in and return Authorization header dict."""
    r = client.post('/api/v1/auth/login',
                    json={'email': email, 'password': password})
    token = r.get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}
