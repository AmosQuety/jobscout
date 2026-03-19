from app.models import User, Job, SavedJob, JobApplication, JobFetchLog
from datetime import datetime, timezone

def test_user_model(db):
    user = User(email='test_model@example.com', first_name='Test', last_name='Model')
    user.set_password('pass123')
    db.session.add(user)
    db.session.commit()
    
    assert user.check_password('pass123') is True
    assert user.check_password('wrongpass') is False
    
    data = user.to_dict()
    assert data['email'] == 'test_model@example.com'
    assert data['first_name'] == 'Test'
    assert str(user) == '<User test_model@example.com>'


def test_job_model(db):
    job = Job(
        title='Backend Eng',
        company='Startup',
        link='http://example.com/job2',
        source='test_source',
        pub_date=datetime.now(timezone.utc)
    )
    db.session.add(job)
    db.session.commit()
    
    job.increment_views()
    db.session.refresh(job)
    assert job.view_count == 1
    
    data = job.to_dict()
    assert data['title'] == 'Backend Eng'
    assert data['view_count'] == 1
    assert '<Job Backend Eng @ Startup>' in str(job)


def test_saved_job_model(db, sample_user, sample_job):
    saved = SavedJob(user_id=sample_user.id, job_id=sample_job.id, notes='Test note')
    db.session.add(saved)
    db.session.commit()
    
    data = saved.to_dict()
    assert data['notes'] == 'Test note'
    assert data['job']['title'] == sample_job.title
    assert '<SavedJob' in str(saved)


def test_job_application_model(db, sample_user, sample_job):
    app = JobApplication(user_id=sample_user.id, job_id=sample_job.id, notes='App note', status='applied')
    db.session.add(app)
    db.session.commit()
    
    data = app.to_dict()
    assert data['notes'] == 'App note'
    assert data['status'] == 'applied'
    assert data['job']['title'] == sample_job.title
    assert '<JobApplication' in str(app)


def test_job_fetch_log(db):
    log = JobFetchLog(
        source='test_source',
        status='success',
        jobs_found=10,
        jobs_added=5,
        duration_seconds=2.5
    )
    db.session.add(log)
    db.session.commit()
    
    data = log.to_dict()
    assert data['source'] == 'test_source'
    assert data['jobs_added'] == 5
    assert '<JobFetchLog' in str(log)
