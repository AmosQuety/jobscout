# app/routes/admin.py - Admin-only endpoints
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import text

from app.models import db, JobFetchLog
from app.utils.decorators import admin_required

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/api/v1/admin/scraper-health', methods=['GET'])
@jwt_required()
@admin_required
def scraper_health():
    """
    Returns the latest fetch log for every scraper source.
    Useful to quickly see which scrapers are succeeding and which are failing.
    """
    # Subquery: latest fetch log per source
    subq = (
        db.session.query(
            JobFetchLog.source,
            db.func.max(JobFetchLog.fetch_date).label('latest')
        )
        .group_by(JobFetchLog.source)
        .subquery()
    )

    latest_logs = (
        db.session.query(JobFetchLog)
        .join(
            subq,
            (JobFetchLog.source == subq.c.source) &
            (JobFetchLog.fetch_date == subq.c.latest)
        )
        .all()
    )

    result = []
    for log in latest_logs:
        result.append({
            'source': log.source,
            'status': log.status,
            'jobs_found': log.jobs_found,
            'jobs_added': log.jobs_added,
            'duration_seconds': round(log.duration_seconds or 0, 2),
            'error_message': log.error_message,
            'fetch_date': log.fetch_date.isoformat() if log.fetch_date else None,
        })

    # Sort: failed first, then by source name
    result.sort(key=lambda x: (0 if x['status'] == 'failed' else 1, x['source']))

    return jsonify({
        'scrapers': result,
        'total': len(result),
        'healthy': sum(1 for s in result if s['status'] == 'success'),
        'failing': sum(1 for s in result if s['status'] == 'failed'),
    }), 200
