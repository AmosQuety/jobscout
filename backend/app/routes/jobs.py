# app/routes/jobs.py - Job search, saved jobs and the application tracker
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request
from marshmallow import Schema, ValidationError, fields, validate
from sqlalchemy import func, or_, update

from app.models import APPLICATION_STATUSES, Job, JobApplication, SavedJob, db
from app.services.search import active_jobs_query, apply_filters, clean_filters
from app.utils.decorators import limiter, optional_jwt
from app.utils.text import JOB_TYPES
from config import COUNTRY_NAMES, JOB_SOURCES, source_label

jobs_bp = Blueprint('jobs', __name__, url_prefix='/api/v1/jobs')


def get_current_user_id():
    """Return the current user's integer ID, or None if unauthenticated."""
    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        if identity is None or str(identity).lower() in ('none', 'null', 'undefined'):
            return None
        return int(identity)
    except Exception:
        # Optional auth: a missing or bad token simply means "anonymous".
        return None


# ==========================================
# VALIDATION SCHEMAS
# ==========================================

class SaveJobSchema(Schema):
    notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=5000))


class ApplicationSchema(Schema):
    notes = fields.Str(required=False, allow_none=True, validate=validate.Length(max=5000))
    status = fields.Str(required=False, validate=validate.OneOf(APPLICATION_STATUSES))


def _pagination(paginated, page, per_page):
    return {
        "total": paginated.total,
        "pages": paginated.pages,
        "current_page": page,
        "per_page": per_page,
        "has_next": paginated.has_next,
        "has_prev": paginated.has_prev,
    }


def _page_args(default_per_page=20):
    page = max(request.args.get('page', 1, type=int) or 1, 1)
    per_page = request.args.get('per_page', default_per_page, type=int) or default_per_page
    return page, min(max(per_page, 1), 100)


# ==========================================
# JOB LISTING & SEARCH
# ==========================================

@jobs_bp.route('', methods=['GET'])
@limiter.limit("100 per minute")
@optional_jwt()
def get_jobs():
    """
    Search active jobs.
    Query parameters:
    - page, per_page (max 100)
    - search: words to find in title, company, description, location or category
      (every word must match)
    - company, location, country (UG, KE, TZ ...), source, job_type, category
    - remote: true to show remote jobs only
    - days: jobs posted in the last N days
    - featured: true for featured jobs only
    - sort_by: pub_date, title, company, view_count, created_at
    - order: asc, desc
    """
    page, per_page = _page_args()

    sort_by = request.args.get('sort_by', 'pub_date')
    order = request.args.get('order', 'desc').lower()
    valid_sort_fields = ['pub_date', 'title', 'company', 'view_count', 'created_at']
    if sort_by not in valid_sort_fields:
        return jsonify({"error": f"Invalid sort_by. Must be one of: {valid_sort_fields}"}), 400
    if order not in ['asc', 'desc']:
        return jsonify({"error": "Invalid order. Must be 'asc' or 'desc'"}), 400

    filters = clean_filters(request.args)
    filters['company'] = request.args.get('company', '').strip()
    days = request.args.get('days', type=int)
    if days and days > 0:
        filters['days'] = min(days, 365)
    if request.args.get('featured', '').lower() in ('1', 'true', 'yes'):
        filters['featured'] = True

    query = apply_filters(active_jobs_query(), filters)
    sort_column = getattr(Job, sort_by)
    primary = sort_column.desc() if order == 'desc' else sort_column.asc()
    query = query.order_by(Job.is_featured.desc(), primary, Job.id.desc())

    try:
        paginated = query.paginate(page=page, per_page=per_page, error_out=False)

        current_user_id = get_current_user_id()
        saved_job_ids, applied_job_ids = set(), set()
        if current_user_id and paginated.items:
            job_ids = [job.id for job in paginated.items]
            saved_job_ids = {
                sj.job_id for sj in SavedJob.query.filter(
                    SavedJob.user_id == current_user_id, SavedJob.job_id.in_(job_ids))
            }
            applied_job_ids = {
                a.job_id for a in JobApplication.query.filter(
                    JobApplication.user_id == current_user_id, JobApplication.job_id.in_(job_ids))
            }

        jobs_data = []
        for job in paginated.items:
            job_dict = job.to_dict(summary=True)
            if current_user_id:
                job_dict['is_saved'] = job.id in saved_job_ids
                job_dict['is_applied'] = job.id in applied_job_ids
            jobs_data.append(job_dict)

        return jsonify({"jobs": jobs_data, "pagination": _pagination(paginated, page, per_page)}), 200

    except Exception:
        current_app.logger.exception('get_jobs failed')
        return jsonify({"error": "Failed to fetch jobs"}), 500


@jobs_bp.route('/sources', methods=['GET'])
@limiter.limit("100 per minute")
def get_sources():
    """
    List the sources that have active jobs or are switched on.
    Query parameters:
    - country: optional country code (UG, KE, TZ)
    """
    country = request.args.get('country', '').strip().upper()
    counts = dict(
        db.session.query(Job.source, func.count(Job.id))
        .filter(Job.is_active.is_(True)).group_by(Job.source).all()
    )

    names = {name for name, cfg in JOB_SOURCES.items() if cfg.get('enabled', True)} | set(counts)
    sources = []
    for name in names:
        cfg = JOB_SOURCES.get(name, {})
        source_country = (cfg.get('country') or '').upper()
        if country and source_country != country:
            continue
        sources.append({
            'source': name,
            'label': source_label(name),
            'type': cfg.get('type', 'legacy'),
            'country': source_country or None,
            'country_name': COUNTRY_NAMES.get(source_country),
            'description': cfg.get('description'),
            'enabled': bool(cfg.get('enabled', False)) if cfg else False,
            'active_jobs': counts.get(name, 0),
        })

    sources.sort(key=lambda item: (item.get('country') or 'ZZ', item['label'].lower()))
    countries = sorted({item['country'] for item in sources if item.get('country')})
    return jsonify({'sources': sources, 'countries': countries}), 200


@jobs_bp.route('/facets', methods=['GET'])
@limiter.limit("100 per minute")
def get_facets():
    """Counts used to build the filter menus (countries, job types, sources)."""
    base = active_jobs_query()

    def counts(column):
        return [
            {'value': value, 'count': count}
            for value, count in base.with_entities(column, func.count(Job.id))
            .filter(column.isnot(None)).group_by(column)
            .order_by(func.count(Job.id).desc()).all()
        ]

    countries = [
        {**c, 'label': COUNTRY_NAMES.get(c['value'], c['value'])} for c in counts(Job.country)
    ]
    sources = [{**s, 'label': source_label(s['value'])} for s in counts(Job.source)]
    return jsonify({
        'total': base.count(),
        'remote': base.filter(Job.is_remote.is_(True)).count(),
        'countries': countries,
        'job_types': counts(Job.job_type),
        'sources': sources,
        'known_job_types': JOB_TYPES,
    }), 200


@jobs_bp.route('/<int:job_id>', methods=['GET'])
@limiter.limit("200 per minute")
@optional_jwt()
def get_job(job_id):
    """Get a single job by ID and increment its view count."""
    job = db.session.get(Job, job_id)
    if not job or not job.is_active:
        return jsonify({"error": "Job not found"}), 404

    # Link previews and the frontend's server render pass preview=1 so they
    # don't count as views.
    if request.args.get('preview') != '1':
        job.increment_views()
    job_dict = job.to_dict(include_relationships=True)

    current_user_id = get_current_user_id()
    if current_user_id:
        saved = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
        application = JobApplication.query.filter_by(user_id=current_user_id, job_id=job_id).first()
        job_dict['is_saved'] = saved is not None
        job_dict['is_applied'] = application is not None
        if application:
            job_dict['application_status'] = application.status
            job_dict['application_id'] = application.id

    return jsonify(job_dict), 200


@jobs_bp.route('/<int:job_id>/similar', methods=['GET'])
@limiter.limit("100 per minute")
def similar_jobs(job_id):
    """A few other active jobs with a similar title or the same company."""
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    words = [w for w in (job.title or '').split() if len(w) > 3][:3]
    conditions = [Job.title.ilike(f'%{w}%') for w in words]
    if job.company:
        conditions.append(Job.company == job.company)
    if not conditions:
        return jsonify({'jobs': []}), 200
    rows = (
        active_jobs_query().filter(Job.id != job.id, or_(*conditions))
        .order_by(Job.pub_date.desc()).limit(5).all()
    )
    return jsonify({'jobs': [j.to_dict(summary=True) for j in rows]}), 200


# ==========================================
# SAVED JOBS
# ==========================================

@jobs_bp.route('/<int:job_id>/save', methods=['POST'])
@jwt_required()
@limiter.limit("50 per minute")
def save_job(job_id):
    """Save a job for later."""
    current_user_id = get_current_user_id()
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first():
        return jsonify({"error": "Job already saved"}), 409

    try:
        data = SaveJobSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    try:
        saved_job = SavedJob(user_id=current_user_id, job_id=job_id, notes=data.get('notes'))
        db.session.add(saved_job)
        db.session.commit()
        return jsonify({"message": "Job saved successfully", "saved_job": saved_job.to_dict()}), 201
    except Exception:
        db.session.rollback()
        current_app.logger.exception('save_job failed')
        return jsonify({"error": "Failed to save job"}), 500


@jobs_bp.route('/<int:job_id>/unsave', methods=['DELETE'])
@jwt_required()
@limiter.limit("50 per minute")
def unsave_job(job_id):
    """Remove a job from saved jobs."""
    current_user_id = get_current_user_id()
    saved_job = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
    if not saved_job:
        return jsonify({"error": "Saved job not found"}), 404
    try:
        db.session.delete(saved_job)
        db.session.commit()
        return jsonify({"message": "Job removed from saved jobs"}), 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception('unsave_job failed')
        return jsonify({"error": "Failed to unsave job"}), 500


@jobs_bp.route('/<int:job_id>/save', methods=['PUT'])
@jwt_required()
@limiter.limit("50 per minute")
def update_saved_job(job_id):
    """Update the notes on a saved job."""
    current_user_id = get_current_user_id()
    saved_job = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
    if not saved_job:
        return jsonify({"error": "Saved job not found"}), 404
    try:
        data = SaveJobSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400
    saved_job.notes = data.get('notes')
    db.session.commit()
    return jsonify({"message": "Saved job updated", "saved_job": saved_job.to_dict()}), 200


@jobs_bp.route('/saved', methods=['GET'])
@jwt_required()
@limiter.limit("100 per minute")
def get_saved_jobs():
    """Get the user's saved jobs, newest first."""
    current_user_id = get_current_user_id()
    page, per_page = _page_args()
    query = SavedJob.query.filter_by(user_id=current_user_id).order_by(SavedJob.created_at.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        "saved_jobs": [sj.to_dict() for sj in paginated.items],
        "pagination": _pagination(paginated, page, per_page),
    }), 200


@jobs_bp.route('/saved/ids', methods=['GET'])
@jwt_required()
@limiter.limit("100 per minute")
def get_saved_job_ids():
    """All saved job IDs, so the UI can mark bookmarks without paging."""
    current_user_id = get_current_user_id()
    ids = [row[0] for row in db.session.query(SavedJob.job_id).filter_by(user_id=current_user_id)]
    return jsonify({"job_ids": ids}), 200


# ==========================================
# JOB APPLICATIONS
# ==========================================

@jobs_bp.route('/<int:job_id>/apply', methods=['POST'])
@jwt_required()
@limiter.limit("20 per minute")
def apply_to_job(job_id):
    """Record that the user applied to a job (JobScout links out to apply)."""
    current_user_id = get_current_user_id()
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if JobApplication.query.filter_by(user_id=current_user_id, job_id=job_id).first():
        return jsonify({"error": "Already applied to this job"}), 409

    try:
        data = ApplicationSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    try:
        application = JobApplication(
            user_id=current_user_id,
            job_id=job_id,
            notes=data.get('notes'),
            status=data.get('status', 'applied'),
        )
        db.session.add(application)
        db.session.execute(
            update(Job).where(Job.id == job_id).values(application_count=Job.application_count + 1)
        )
        db.session.commit()
        return jsonify({"message": "Application recorded successfully",
                        "application": application.to_dict()}), 201
    except Exception:
        db.session.rollback()
        current_app.logger.exception('apply_to_job failed')
        return jsonify({"error": "Failed to record application"}), 500


@jobs_bp.route('/applications', methods=['GET'])
@jwt_required()
@limiter.limit("100 per minute")
def get_applications():
    """Get the user's applications, with a count per status."""
    current_user_id = get_current_user_id()
    page, per_page = _page_args()
    status = request.args.get('status')

    query = JobApplication.query.filter_by(user_id=current_user_id)
    if status:
        query = query.filter_by(status=status)
    query = query.order_by(JobApplication.updated_at.desc(), JobApplication.applied_date.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)

    by_status = dict(
        db.session.query(JobApplication.status, func.count(JobApplication.id))
        .filter(JobApplication.user_id == current_user_id)
        .group_by(JobApplication.status).all()
    )
    return jsonify({
        "applications": [a.to_dict() for a in paginated.items],
        "pagination": _pagination(paginated, page, per_page),
        "status_counts": by_status,
        "statuses": APPLICATION_STATUSES,
    }), 200


@jobs_bp.route('/applications/<int:application_id>', methods=['PUT'])
@jwt_required()
def update_application(application_id):
    """Update application status or notes."""
    current_user_id = get_current_user_id()
    application = JobApplication.query.filter_by(id=application_id, user_id=current_user_id).first()
    if not application:
        return jsonify({"error": "Application not found"}), 404

    try:
        data = ApplicationSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    try:
        if 'status' in data:
            application.status = data['status']
        if 'notes' in data:
            application.notes = data['notes']
        db.session.commit()
        return jsonify({"message": "Application updated successfully",
                        "application": application.to_dict()}), 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception('update_application failed')
        return jsonify({"error": "Failed to update application"}), 500


@jobs_bp.route('/applications/<int:application_id>', methods=['DELETE'])
@jwt_required()
def delete_application(application_id):
    """Remove an application from the tracker."""
    current_user_id = get_current_user_id()
    application = JobApplication.query.filter_by(id=application_id, user_id=current_user_id).first()
    if not application:
        return jsonify({"error": "Application not found"}), 404
    job_id = application.job_id
    db.session.delete(application)
    db.session.execute(
        update(Job).where(Job.id == job_id, Job.application_count > 0)
        .values(application_count=Job.application_count - 1)
    )
    db.session.commit()
    return jsonify({"message": "Application removed"}), 200


# ==========================================
# STATISTICS
# ==========================================

@jobs_bp.route('/stats', methods=['GET'])
@limiter.limit("50 per minute")
def get_job_stats():
    """Headline numbers for the home page."""
    base = active_jobs_query()
    total_jobs = base.count()

    jobs_by_source = base.with_entities(Job.source, func.count(Job.id)).group_by(Job.source).all()
    jobs_by_country = (
        base.with_entities(Job.country, func.count(Job.id))
        .filter(Job.country.isnot(None)).group_by(Job.country).all()
    )
    jobs_by_location = (
        base.with_entities(Job.location, func.count(Job.id))
        .filter(Job.location.isnot(None))
        .group_by(Job.location).order_by(func.count(Job.id).desc()).limit(10).all()
    )
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_jobs = base.filter(Job.pub_date >= seven_days_ago).count()
    companies = base.with_entities(func.count(func.distinct(Job.company))).scalar() or 0

    return jsonify({
        "total_jobs": total_jobs,
        "recent_jobs_7_days": recent_jobs,
        "companies": companies,
        "remote_jobs": base.filter(Job.is_remote.is_(True)).count(),
        "by_source": [{"source": s, "label": source_label(s), "count": c} for s, c in jobs_by_source],
        "by_country": [{"country": c, "count": n} for c, n in sorted(jobs_by_country)],
        "top_locations": [{"location": l, "count": c} for l, c in jobs_by_location],
    }), 200
