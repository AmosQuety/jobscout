from datetime import datetime, timedelta, timezone

from app.models import Job, SavedSearch
from app.services import mailer
from app.services.alerts import send_due_alerts
from app.services.tokens import make_unsubscribe_token
from tests.conftest import auth_headers

NOW = datetime.now(timezone.utc)


def add_job(db, title, link, created=None, **kw):
    job = Job(title=title, link=link, source=kw.pop('source', 'unjobs_ug'), country=kw.pop('country', 'UG'),
              company='Org', location='Kampala', pub_date=NOW, expiry_date=NOW + timedelta(days=30),
              created_at=created or NOW, **kw)
    db.session.add(job)
    db.session.commit()
    return job


def test_alert_crud(client, sample_user, db):
    h = auth_headers(client)
    r = client.post('/api/v1/alerts', headers=h, json={'filters': {'search': 'python', 'country': 'ug', 'junk': 1}})
    assert r.status_code == 201, r.get_json()
    alert = r.get_json()['alert']
    assert alert['filters'] == {'search': 'python', 'country': 'UG'}
    assert alert['name'] == 'python · UG'
    assert alert['frequency'] == 'daily'

    dup = client.post('/api/v1/alerts', headers=h, json={'filters': {'search': 'python', 'country': 'UG'}})
    assert dup.status_code == 409

    r = client.put(f"/api/v1/alerts/{alert['id']}", headers=h, json={'frequency': 'weekly', 'name': 'Python jobs'})
    assert r.get_json()['alert']['frequency'] == 'weekly'

    bad = client.put(f"/api/v1/alerts/{alert['id']}", headers=h, json={'frequency': 'hourly'})
    assert bad.status_code == 400

    assert len(client.get('/api/v1/alerts', headers=h).get_json()['alerts']) == 1
    assert client.delete(f"/api/v1/alerts/{alert['id']}", headers=h).status_code == 200
    assert client.get('/api/v1/alerts', headers=h).get_json()['alerts'] == []


def test_alerts_require_login(client):
    assert client.get('/api/v1/alerts').status_code == 401


def test_other_users_cannot_touch_alert(client, sample_user, admin_user, db):
    s = SavedSearch(user_id=admin_user.id, name='x', filters={}, frequency='daily')
    db.session.add(s)
    db.session.commit()
    h = auth_headers(client)
    assert client.delete(f'/api/v1/alerts/{s.id}', headers=h).status_code == 404


def test_send_due_alerts_emails_only_new_matches(app, sample_user, db):
    mailer.outbox.clear()
    search = SavedSearch(user_id=sample_user.id, name='Data jobs', filters={'search': 'data'},
                         frequency='daily', created_at=NOW - timedelta(days=2))
    db.session.add(search)
    db.session.commit()
    add_job(db, 'Data Analyst', 'https://x.example/1', created=NOW - timedelta(hours=3))
    add_job(db, 'Driver', 'https://x.example/2', created=NOW - timedelta(hours=3))
    add_job(db, 'Data Engineer (old)', 'https://x.example/3', created=NOW - timedelta(days=5))
    add_job(db, 'Remote Data Scientist', 'https://x.example/4', created=NOW - timedelta(hours=1),
            source='remotive', country=None)

    stats = send_due_alerts(now=NOW)
    assert stats['sent'] == 1
    msg = mailer.outbox[-1]
    body = msg.get_body(('plain',)).get_content()
    assert msg['To'] == 'test@example.com'
    assert 'Data Analyst' in body
    assert 'Driver' not in body and '(old)' not in body
    # Remotive's terms rule out using its jobs in emails.
    assert 'Remote Data Scientist' not in body
    assert 'http://frontend.test/alerts/unsubscribe?token=' in body

    # Not due again until a day has passed.
    assert send_due_alerts(now=NOW + timedelta(hours=2))['sent'] == 0


def test_unsubscribe_link(client, sample_user, db):
    s = SavedSearch(user_id=sample_user.id, name='x', filters={}, frequency='daily')
    db.session.add(s)
    db.session.commit()
    token = make_unsubscribe_token(s)
    assert client.post('/api/v1/alerts/unsubscribe', json={'token': 'nope'}).status_code == 400
    r = client.post('/api/v1/alerts/unsubscribe', json={'token': token})
    assert r.status_code == 200
    assert db.session.get(SavedSearch, s.id).frequency == 'off'


def test_cli_send_alerts(app, db):
    result = app.test_cli_runner().invoke(args=['send-alerts'])
    assert result.exit_code == 0 and 'sent' in result.output
