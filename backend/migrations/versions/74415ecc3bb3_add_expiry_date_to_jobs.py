"""Baseline schema (users, jobs, saved jobs, applications, fetch logs)

Revision ID: 74415ecc3bb3
Revises:
Create Date: 2026-03-15 13:49:26.543991

This revision used to only add ``jobs.expiry_date``, which made
``flask db upgrade`` fail on an empty database (the ``jobs`` table did not
exist yet). It now creates the original tables when they are missing and adds
``expiry_date`` when it is missing, so it works on a fresh database and on
one that was created earlier with ``db.create_all()``.
"""
from alembic import op
import sqlalchemy as sa


revision = '74415ecc3bb3'
down_revision = None
branch_labels = None
depends_on = None


def _tables():
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table):
    return {c['name'] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade():
    tables = _tables()

    if 'users' not in tables:
        op.create_table(
            'users',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('email', sa.String(255), nullable=False),
            sa.Column('password_hash', sa.String(255), nullable=False),
            sa.Column('first_name', sa.String(100), nullable=False),
            sa.Column('last_name', sa.String(100), nullable=False),
            sa.Column('is_admin', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('created_at', sa.DateTime(timezone=True)),
            sa.Column('updated_at', sa.DateTime(timezone=True)),
        )
        op.create_index('ix_users_email', 'users', ['email'], unique=True)

    if 'jobs' not in tables:
        op.create_table(
            'jobs',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('title', sa.String(500), nullable=False),
            sa.Column('company', sa.String(255)),
            sa.Column('location', sa.String(255)),
            sa.Column('link', sa.String(2048), nullable=False),
            sa.Column('description', sa.Text()),
            sa.Column('source', sa.String(100), nullable=False),
            sa.Column('job_type', sa.String(50)),
            sa.Column('pub_date', sa.DateTime(timezone=True)),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('is_featured', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('view_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('application_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('expiry_date', sa.DateTime(timezone=True)),
            sa.Column('created_at', sa.DateTime(timezone=True)),
            sa.Column('updated_at', sa.DateTime(timezone=True)),
        )
        op.create_index('ix_jobs_link', 'jobs', ['link'], unique=True)
        op.create_index('ix_jobs_source', 'jobs', ['source'])
        op.create_index('ix_jobs_pub_date', 'jobs', ['pub_date'])
        op.create_index('ix_jobs_is_active', 'jobs', ['is_active'])
        op.create_index('ix_jobs_expiry_date', 'jobs', ['expiry_date'])
    elif 'expiry_date' not in _columns('jobs'):
        with op.batch_alter_table('jobs') as batch_op:
            batch_op.add_column(sa.Column('expiry_date', sa.DateTime(timezone=True), nullable=True))
            batch_op.create_index('ix_jobs_expiry_date', ['expiry_date'], unique=False)

    if 'saved_jobs' not in tables:
        op.create_table(
            'saved_jobs',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('job_id', sa.Integer(), sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False),
            sa.Column('notes', sa.Text()),
            sa.Column('created_at', sa.DateTime(timezone=True)),
            sa.UniqueConstraint('user_id', 'job_id', name='uq_saved_job_user_job'),
        )
        op.create_index('ix_saved_jobs_user_id', 'saved_jobs', ['user_id'])
        op.create_index('ix_saved_jobs_job_id', 'saved_jobs', ['job_id'])

    if 'job_applications' not in tables:
        op.create_table(
            'job_applications',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('job_id', sa.Integer(), sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False),
            sa.Column('status', sa.String(50), nullable=False, server_default='applied'),
            sa.Column('notes', sa.Text()),
            sa.Column('applied_date', sa.DateTime(timezone=True)),
            sa.Column('updated_at', sa.DateTime(timezone=True)),
            sa.UniqueConstraint('user_id', 'job_id', name='uq_application_user_job'),
        )
        op.create_index('ix_job_applications_user_id', 'job_applications', ['user_id'])
        op.create_index('ix_job_applications_job_id', 'job_applications', ['job_id'])

    if 'job_fetch_logs' not in tables:
        op.create_table(
            'job_fetch_logs',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('source', sa.String(100), nullable=False),
            sa.Column('fetch_date', sa.DateTime(timezone=True)),
            sa.Column('status', sa.String(50), nullable=False),
            sa.Column('jobs_found', sa.Integer(), server_default='0'),
            sa.Column('jobs_added', sa.Integer(), server_default='0'),
            sa.Column('error_message', sa.Text()),
            sa.Column('duration_seconds', sa.Float()),
        )
        op.create_index('ix_job_fetch_logs_source', 'job_fetch_logs', ['source'])
        op.create_index('ix_job_fetch_logs_fetch_date', 'job_fetch_logs', ['fetch_date'])


def downgrade():
    # Dropping the whole schema is too destructive to do automatically.
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.drop_index('ix_jobs_expiry_date')
        batch_op.drop_column('expiry_date')
