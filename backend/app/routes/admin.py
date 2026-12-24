# app/routes/admin.py - Admin-only endpoints
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from marshmallow import Schema, ValidationError, fields

from app.models import Job, JobFetchLog, SavedSearch, User, db
from app.utils.decorators import admin_required
from config import JOB_SOURCES, source_label

admin_bp = Blueprint('admin', __name__, url_prefix='/api/v1/admin')


@admin_bp.route('/scraper-health', methods=['GET'])
@jwt_required()
@admin_required
def scraper_health():
    """The latest run of every source, failing ones first, plus sources
    that are configured but have never run."""
    subq = (
        db.session.query(JobFetchLog.source, db.func.max(JobFetchLog.id).label('latest_id'))
        .group_by(JobFetchLog.source).subquery()
    )
    latest_logs = (
        db.session.query(JobFetchLog)
        .join(subq, JobFetchLog.id == subq.c.latest_id).all()
    )

    result = []
    seen = set()
    for log in latest_logs:
        seen.add(log.source)
        cfg = JOB_SOURCES.get(log.source, {})
        result.append({
            'source': log.source,
            'label': source_label(log.source),
            'enabled': bool(cfg.get('enabled', False)),
            'status': log.status,
            'jobs_found': log.jobs_found,
            'jobs_added': log.jobs_added,
            'jobs_updated': log.jobs_updated,
            'jobs_skipped': log.jobs_skipped,
            'duration_seconds': round(log.duration_seconds or 0, 2),
            'error_message': log.error_message,
            'fetch_date': log.fetch_date.isoformat() if log.fetch_date else None,
        })
    for name, cfg in JOB_SOURCES.items():
        if name not in seen:
            result.append({
                'source': name, 'label': source_label(name),
                'enabled': bool(cfg.get('enabled', True)), 'status': 'never_run',
                'jobs_found': 0, 'jobs_added': 0, 'jobs_updated': 0, 'jobs_skipped': 0,
                'duration_seconds': 0, 'error_message': None, 'fetch_date': None,
            })

    order = {'failed': 0, 'never_run': 1, 'running': 2, 'success': 3}
    result.sort(key=lambda x: (order.get(x['status'], 4), x['source']))

    return jsonify({
        'scrapers': result,
        'total': len(result),
        'healthy': sum(1 for s in result if s['status'] == 'success'),
        'failing': sum(1 for s in result if s['status'] == 'failed'),
    }), 200


@admin_bp.route('/overview', methods=['GET'])
@jwt_required()
@admin_required
def overview():
    return jsonify({
        'users': User.query.count(),
        'active_jobs': Job.query.filter_by(is_active=True).count(),
        'all_jobs': Job.query.count(),
        'alerts': SavedSearch.query.filter(SavedSearch.frequency != 'off').count(),
    }), 200


class JobModerationSchema(Schema):
    is_active = fields.Bool()
    is_featured = fields.Bool()


@admin_bp.route('/jobs/<int:job_id>', methods=['PATCH'])
@jwt_required()
@admin_required
def moderate_job(job_id):
    """Hide a bad listing or feature a good one."""
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    try:
        data = JobModerationSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400
    for key, value in data.items():
        setattr(job, key, value)
    db.session.commit()
    return jsonify({'message': 'Job updated', 'job': job.to_dict(summary=True)}), 200
