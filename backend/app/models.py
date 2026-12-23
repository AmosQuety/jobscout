from datetime import datetime, timezone
from sqlalchemy import update
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt

db = SQLAlchemy()
bcrypt = Bcrypt()


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    saved_jobs = db.relationship('SavedJob', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    applications = db.relationship('JobApplication', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    saved_searches = db.relationship('SavedSearch', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password: str):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password: str) -> bool:
        return bcrypt.check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<User {self.email}>'


class Job(db.Model):
    __tablename__ = 'jobs'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    company = db.Column(db.String(255), nullable=True)
    location = db.Column(db.String(255), nullable=True)
    link = db.Column(db.String(2048), nullable=False, unique=True, index=True)
    description = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(100), nullable=False, index=True)
    job_type = db.Column(db.String(50), nullable=True)  # full-time, part-time, contract, internship
    pub_date = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    is_featured = db.Column(db.Boolean, default=False, nullable=False)
    view_count = db.Column(db.Integer, default=0, nullable=False)
    application_count = db.Column(db.Integer, default=0, nullable=False)
    expiry_date = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    # Two-letter country code (UG, KE, TZ, ...) or None for remote/unknown.
    country = db.Column(db.String(2), nullable=True, index=True)
    is_remote = db.Column(db.Boolean, default=False, nullable=False, index=True)
    category = db.Column(db.String(255), nullable=True)
    salary = db.Column(db.String(255), nullable=True)
    external_id = db.Column(db.String(255), nullable=True)
    # Same value for one vacancy posted on several boards; used to merge duplicates.
    fingerprint = db.Column(db.String(40), nullable=True, index=True)
    last_seen_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    saved_by = db.relationship('SavedJob', backref='job', lazy='dynamic', cascade='all, delete-orphan')
    applicants = db.relationship('JobApplication', backref='job', lazy='dynamic', cascade='all, delete-orphan')

    def increment_views(self):
        db.session.execute(
            update(Job).where(Job.id == self.id).values(view_count=Job.view_count + 1)
        )
        db.session.commit()

    def to_dict(self, include_relationships=False, summary=False):
        from config import source_label
        description = self.description
        if summary and description and len(description) > 300:
            description = description[:300].rsplit(' ', 1)[0] + '…'
        data = {
            'id': self.id,
            'title': self.title,
            'company': self.company,
            'location': self.location,
            'link': self.link,
            'description': description,
            'source': self.source,
            'source_label': source_label(self.source),
            'country': self.country,
            'is_remote': bool(self.is_remote),
            'category': self.category,
            'salary': self.salary,
            'job_type': self.job_type,
            'pub_date': self.pub_date.isoformat() if self.pub_date else None,
            'is_active': self.is_active,
            'is_featured': self.is_featured,
            'view_count': self.view_count,
            'application_count': self.application_count,
            'expiry_date': self.expiry_date.isoformat() if self.expiry_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        return data

    def __repr__(self):
        return f'<Job {self.title} @ {self.company}>'


class SavedJob(db.Model):
    __tablename__ = 'saved_jobs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'job_id', name='uq_saved_job_user_job'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'job_id': self.job_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'job': self.job.to_dict() if self.job else None,
        }

    def __repr__(self):
        return f'<SavedJob user={self.user_id} job={self.job_id}>'


class JobApplication(db.Model):
    __tablename__ = 'job_applications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True)
    status = db.Column(
        db.String(50),
        nullable=False,
        default='applied'
    )  # applied, interviewing, rejected, accepted
    notes = db.Column(db.Text, nullable=True)
    applied_date = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'job_id', name='uq_application_user_job'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'job_id': self.job_id,
            'status': self.status,
            'notes': self.notes,
            'applied_date': self.applied_date.isoformat() if self.applied_date else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'job': self.job.to_dict() if self.job else None,
        }

    def __repr__(self):
        return f'<JobApplication user={self.user_id} job={self.job_id} status={self.status}>'


class JobFetchLog(db.Model):
    __tablename__ = 'job_fetch_logs'

    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(100), nullable=False, index=True)
    fetch_date = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    status = db.Column(db.String(50), nullable=False)  # running, success, failed
    jobs_found = db.Column(db.Integer, default=0)
    jobs_added = db.Column(db.Integer, default=0)
    jobs_updated = db.Column(db.Integer, default=0)
    jobs_skipped = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, nullable=True)
    duration_seconds = db.Column(db.Float, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'source': self.source,
            'fetch_date': self.fetch_date.isoformat() if self.fetch_date else None,
            'status': self.status,
            'jobs_found': self.jobs_found,
            'jobs_added': self.jobs_added,
            'jobs_updated': self.jobs_updated,
            'jobs_skipped': self.jobs_skipped,
            'error_message': self.error_message,
            'duration_seconds': self.duration_seconds,
        }

    def __repr__(self):
        return f'<JobFetchLog source={self.source} status={self.status}>'


APPLICATION_STATUSES = ['saved', 'applied', 'interviewing', 'offer', 'rejected', 'accepted', 'withdrawn']
ALERT_FREQUENCIES = ['daily', 'weekly', 'off']
SEARCH_FILTER_KEYS = ['search', 'country', 'location', 'job_type', 'source', 'remote', 'category']


class SavedSearch(db.Model):
    """A search the user wants to re-run, optionally emailed as an alert."""
    __tablename__ = 'saved_searches'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    filters = db.Column(db.JSON, nullable=False, default=dict)
    frequency = db.Column(db.String(10), nullable=False, default='daily')  # daily, weekly, off
    last_sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'filters': self.filters or {},
            'frequency': self.frequency,
            'last_sent_at': self.last_sent_at.isoformat() if self.last_sent_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<SavedSearch user={self.user_id} {self.name!r}>'
