"""Job country/remote/fingerprint columns, fetch-log counters, saved searches

Revision ID: b7d41c2e9a10
Revises: 74415ecc3bb3
Create Date: 2026-12-23 20:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'b7d41c2e9a10'
down_revision = '74415ecc3bb3'
branch_labels = None
depends_on = None

# Country of each source name JobScout has used, to fill jobs.country.
SOURCE_COUNTRIES = {
    'brightermonday_ug': 'UG', 'reliefweb_ug': 'UG', 'newvision_ug': 'UG', 'jobweb_ug': 'UG',
    'ngorecruitment': 'UG', 'unjobs_ug': 'UG', 'csc_ug': 'UG', 'dailymonitor_ug': 'UG',
    'myjobs_ug': 'UG', 'brightermonday_ke': 'KE', 'fuzu_ke': 'KE', 'reliefweb_ke': 'KE',
    'reliefweb_tz': 'TZ',
}


def upgrade():
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.add_column(sa.Column('country', sa.String(2), nullable=True))
        batch_op.add_column(sa.Column('is_remote', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('category', sa.String(255), nullable=True))
        batch_op.add_column(sa.Column('salary', sa.String(255), nullable=True))
        batch_op.add_column(sa.Column('external_id', sa.String(255), nullable=True))
        batch_op.add_column(sa.Column('fingerprint', sa.String(40), nullable=True))
        batch_op.add_column(sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index('ix_jobs_country', ['country'])
        batch_op.create_index('ix_jobs_is_remote', ['is_remote'])
        batch_op.create_index('ix_jobs_fingerprint', ['fingerprint'])
        batch_op.create_index('ix_jobs_created_at', ['created_at'])

    jobs = sa.table('jobs', sa.column('source', sa.String), sa.column('country', sa.String),
                    sa.column('location', sa.String), sa.column('is_remote', sa.Boolean))
    for source, country in SOURCE_COUNTRIES.items():
        op.execute(jobs.update().where(jobs.c.source == source).values(country=country))
    op.execute(jobs.update().where(sa.func.lower(jobs.c.location).like('%remote%')).values(is_remote=True))

    with op.batch_alter_table('job_fetch_logs') as batch_op:
        batch_op.add_column(sa.Column('jobs_updated', sa.Integer(), server_default='0'))
        batch_op.add_column(sa.Column('jobs_skipped', sa.Integer(), server_default='0'))

    op.create_table(
        'saved_searches',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('filters', sa.JSON(), nullable=False),
        sa.Column('frequency', sa.String(10), nullable=False, server_default='daily'),
        sa.Column('last_sent_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_saved_searches_user_id', 'saved_searches', ['user_id'])


def downgrade():
    op.drop_index('ix_saved_searches_user_id', table_name='saved_searches')
    op.drop_table('saved_searches')
    with op.batch_alter_table('job_fetch_logs') as batch_op:
        batch_op.drop_column('jobs_skipped')
        batch_op.drop_column('jobs_updated')
    with op.batch_alter_table('jobs') as batch_op:
        for idx in ('ix_jobs_created_at', 'ix_jobs_fingerprint', 'ix_jobs_is_remote', 'ix_jobs_country'):
            batch_op.drop_index(idx)
        for col in ('last_seen_at', 'fingerprint', 'external_id', 'salary', 'category', 'is_remote', 'country'):
            batch_op.drop_column(col)
