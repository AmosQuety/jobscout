# app/routes/jobs.py - Job routes with advanced features
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, verify_jwt_in_request
from marshmallow import Schema, fields, validate, ValidationError
from sqlalchemy import or_, and_, func, update
from datetime import datetime, timedelta, timezone

from app.models import db, Job, SavedJob, JobApplication, User
from app.utils.decorators import limiter, optional_jwt
from config import JOB_SOURCES

jobs_bp = Blueprint('jobs', __name__, url_prefix='/api/v1/jobs')


def get_current_user_id():
    """Return the current user's integer ID, or None if unauthenticated."""
    try:
        # Check if JWT was verified. We don't log an exception if not, 
        # as many endpoints (like homepage) call this optionally.
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        if identity is None or str(identity).lower() in ('none', 'null', 'undefined'):
            return None
        return int(identity)
    except Exception:
        # Silent failure is intended here for optional auth flows
        return None


# ==========================================
# VALIDATION SCHEMAS
# ==========================================

class SaveJobSchema(Schema):
    notes = fields.Str(required=False, allow_none=True)


class ApplicationSchema(Schema):
    notes = fields.Str(required=False, allow_none=True)
    status = fields.Str(required=False, validate=validate.OneOf(
        ['applied', 'interviewing', 'rejected', 'accepted']
    ))


# ==========================================
# JOB LISTING & SEARCH
# ==========================================

@jobs_bp.route('', methods=['GET'])
@limiter.limit("100 per minute")
@optional_jwt()
def get_jobs():
    """
    Get jobs with advanced filtering, search, and pagination
    Query parameters:
    - page: int (default: 1)
    - per_page: int (default: 20, max: 100)
    - search: str (searches title, company, description)
    - company: str (filter by company)
    - location: str (filter by location)
    - country: str (filter by source country code, e.g. UG, KE, TZ)
    - source: str (filter by source)
    - job_type: str (full-time, part-time, contract, internship)
    - sort_by: str (pub_date, title, company, view_count)
    - order: str (asc, desc)
    - days: int (jobs from last N days)
    - featured: bool (featured jobs only)
    """
    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    
    # Filters
    search = request.args.get('search', '').strip()
    company = request.args.get('company', '').strip()
    location = request.args.get('location', '').strip()
    country = request.args.get('country', '').strip().upper()
    source = request.args.get('source', '').strip()
    job_type = request.args.get('job_type', '').strip()
    days = request.args.get('days', type=int)
    featured = request.args.get('featured', type=bool)
    
    # Sorting
    sort_by = request.args.get('sort_by', 'pub_date')
    order = request.args.get('order', 'desc').lower()
    
    # Validate sort parameters
    valid_sort_fields = ['pub_date', 'title', 'company', 'view_count', 'created_at']
    if sort_by not in valid_sort_fields:
        return jsonify({"error": f"Invalid sort_by. Must be one of: {valid_sort_fields}"}), 400
    
    if order not in ['asc', 'desc']:
        return jsonify({"error": "Invalid order. Must be 'asc' or 'desc'"}), 400
    
    # Build query
    now = datetime.now(timezone.utc)
    query = Job.query.filter(
        Job.is_active == True,
        or_(Job.expiry_date == None, Job.expiry_date > now)
    )
    
    # Apply filters
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Job.title.ilike(search_pattern),
                Job.company.ilike(search_pattern),
                Job.description.ilike(search_pattern),
                Job.location.ilike(search_pattern)
            )
        )
    
    if company:
        query = query.filter(Job.company.ilike(f"%{company}%"))
    
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))

    if country:
        country_sources = [
            source_name
            for source_name, source_config in JOB_SOURCES.items()
            if source_config.get('country', '').upper() == country
        ]
        if country_sources:
            query = query.filter(Job.source.in_(country_sources))
        else:
            query = query.filter(Job.id == -1)
    
    if source:
        query = query.filter(Job.source == source)
    
    if job_type:
        query = query.filter(Job.job_type == job_type)
    
    if days:
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        query = query.filter(Job.pub_date >= cutoff_date)
    
    if featured:
        query = query.filter(Job.is_featured == True)
    
    # Apply sorting
    sort_column = getattr(Job, sort_by)
    if order == 'desc':
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())
    
    # Execute query with pagination
    try:
        paginated = query.paginate(page=page, per_page=per_page, error_out=False)
        
        # Get current user if authenticated
        current_user_id = get_current_user_id()
        saved_job_ids = set()
        applied_job_ids = set()
        
        if current_user_id:
            job_ids = [job.id for job in paginated.items]
            saved_records = SavedJob.query.filter(
                SavedJob.user_id == current_user_id,
                SavedJob.job_id.in_(job_ids)
            ).all()
            applied_records = JobApplication.query.filter(
                JobApplication.user_id == current_user_id,
                JobApplication.job_id.in_(job_ids)
            ).all()
            saved_job_ids = {sj.job_id for sj in saved_records}
            applied_job_ids = {app.job_id for app in applied_records}
        
        # Serialize jobs
        jobs_data = []
        for job in paginated.items:
            job_dict = job.to_dict()
            if current_user_id:
                job_dict['is_saved'] = job.id in saved_job_ids
                job_dict['is_applied'] = job.id in applied_job_ids
            jobs_data.append(job_dict)
        
        return jsonify({
            "jobs": jobs_data,
            "pagination": {
                "total": paginated.total,
                "pages": paginated.pages,
                "current_page": page,
                "per_page": per_page,
                "has_next": paginated.has_next,
                "has_prev": paginated.has_prev
            }
        }), 200
        
    except Exception:
        current_app.logger.exception('get_jobs failed')
        return jsonify({"error": "Failed to fetch jobs"}), 500


@jobs_bp.route('/sources', methods=['GET'])
@limiter.limit("100 per minute")
def get_sources():
    """
    Return enabled source metadata from config.
    Query parameters:
    - country: optional country code (UG, KE, TZ)
    """
    country = request.args.get('country', '').strip().upper()

    sources = []
    for source_name, source_config in JOB_SOURCES.items():
        if not source_config.get('enabled', True):
            continue

        source_country = source_config.get('country', '').upper()
        if country and source_country != country:
            continue

        sources.append({
            'source': source_name,
            'type': source_config.get('type'),
            'country': source_country,
            'country_name': source_config.get('country_name'),
            'description': source_config.get('description'),
        })

    sources.sort(key=lambda item: (item.get('country', ''), item.get('source', '')))
    countries = sorted({item.get('country') for item in sources if item.get('country')})

    return jsonify({
        'sources': sources,
        'countries': countries,
    }), 200


@jobs_bp.route('/<int:job_id>', methods=['GET'])
@limiter.limit("200 per minute")
@optional_jwt()
def get_job(job_id):
    """
    Get a single job by ID and increment view count
    """
    job = Job.query.get(job_id)
    
    if not job or not job.is_active:
        return jsonify({"error": "Job not found"}), 404
    
    # Increment view count
    job.increment_views()
    
    job_dict = job.to_dict(include_relationships=True)
    
    # Add user-specific data if authenticated
    current_user_id = get_current_user_id()
    if current_user_id:
        saved = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
        application = JobApplication.query.filter_by(user_id=current_user_id, job_id=job_id).first()
        
        job_dict['is_saved'] = saved is not None
        job_dict['is_applied'] = application is not None
        if application:
            job_dict['application_status'] = application.status
    
    return jsonify(job_dict), 200


# ==========================================
# SAVED JOBS
# ==========================================

@jobs_bp.route('/<int:job_id>/save', methods=['POST'])
@jwt_required()
@limiter.limit("50 per minute")
def save_job(job_id):
    """
    Save a job for later
    """
    current_user_id = get_current_user_id()
    
    # Check if job exists
    job = Job.query.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    
    # Check if already saved
    existing = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
    if existing:
        return jsonify({"error": "Job already saved"}), 409
    
    try:
        data = request.get_json(silent=True) or {}
        saved_job = SavedJob(
            user_id=current_user_id,
            job_id=job_id,
            notes=data.get('notes')
        )
        db.session.add(saved_job)
        db.session.commit()
        
        return jsonify({
            "message": "Job saved successfully",
            "saved_job": saved_job.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to save job", "message": str(e)}), 500


@jobs_bp.route('/<int:job_id>/unsave', methods=['DELETE'])
@jwt_required()
@limiter.limit("50 per minute")
def unsave_job(job_id):
    """
    Remove a job from saved jobs
    """
    current_user_id = get_current_user_id()
    
    saved_job = SavedJob.query.filter_by(user_id=current_user_id, job_id=job_id).first()
    
    if not saved_job:
        return jsonify({"error": "Saved job not found"}), 404
    
    try:
        db.session.delete(saved_job)
        db.session.commit()
        return jsonify({"message": "Job removed from saved jobs"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to unsave job", "message": str(e)}), 500


@jobs_bp.route('/saved', methods=['GET'])
@jwt_required()
@limiter.limit("100 per minute")
def get_saved_jobs():
    """
    Get user's saved jobs
    """
    current_user_id = get_current_user_id()
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    
    query = SavedJob.query.filter_by(user_id=current_user_id).order_by(SavedJob.created_at.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        "saved_jobs": [sj.to_dict() for sj in paginated.items],
        "pagination": {
            "total": paginated.total,
            "pages": paginated.pages,
            "current_page": page,
            "per_page": per_page
        }
    }), 200


# ==========================================
# JOB APPLICATIONS
# ==========================================

@jobs_bp.route('/<int:job_id>/apply', methods=['POST'])
@jwt_required()
@limiter.limit("20 per minute")
def apply_to_job(job_id):
    """
    Record that user applied to a job
    """
    current_user_id = get_current_user_id()
    
    job = Job.query.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    
    # Check if already applied
    existing = JobApplication.query.filter_by(user_id=current_user_id, job_id=job_id).first()
    if existing:
        return jsonify({"error": "Already applied to this job"}), 409
    
    try:
        data = request.get_json(silent=True) or {}
        application = JobApplication(
            user_id=current_user_id,
            job_id=job_id,
            notes=data.get('notes'),
            status='applied'
        )
        db.session.add(application)

        # Increment application count atomically
        db.session.execute(
            update(Job).where(Job.id == job_id).values(
                application_count=Job.application_count + 1
            )
        )
        
        db.session.commit()
        
        return jsonify({
            "message": "Application recorded successfully",
            "application": application.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to record application", "message": str(e)}), 500


@jobs_bp.route('/applications', methods=['GET'])
@jwt_required()
@limiter.limit("100 per minute")
def get_applications():
    """
    Get user's job applications
    """
    current_user_id = get_current_user_id()
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    status = request.args.get('status')
    
    query = JobApplication.query.filter_by(user_id=current_user_id)
    
    if status:
        query = query.filter_by(status=status)
    
    query = query.order_by(JobApplication.applied_date.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        "applications": [app.to_dict() for app in paginated.items],
        "pagination": {
            "total": paginated.total,
            "pages": paginated.pages,
            "current_page": page,
            "per_page": per_page
        }
    }), 200


@jobs_bp.route('/applications/<int:application_id>', methods=['PUT'])
@jwt_required()
def update_application(application_id):
    """
    Update application status or notes
    """
    current_user_id = get_current_user_id()
    
    application = JobApplication.query.filter_by(
        id=application_id,
        user_id=current_user_id
    ).first()
    
    if not application:
        return jsonify({"error": "Application not found"}), 404
    
    try:
        data = ApplicationSchema().load(request.get_json())
        
        if 'status' in data:
            application.status = data['status']
        if 'notes' in data:
            application.notes = data['notes']
        
        db.session.commit()
        
        return jsonify({
            "message": "Application updated successfully",
            "application": application.to_dict()
        }), 200
        
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to update application", "message": str(e)}), 500


# ==========================================
# STATISTICS & ANALYTICS
# ==========================================

@jobs_bp.route('/stats', methods=['GET'])
@limiter.limit("50 per minute")
def get_job_stats():
    """
    Get job statistics
    """
    total_jobs = Job.query.filter_by(is_active=True).count()
    
    # Jobs by source
    jobs_by_source = db.session.query(
        Job.source,
        func.count(Job.id).label('count')
    ).filter_by(is_active=True).group_by(Job.source).all()

    source_country_map = {
        source_name: source_config.get('country', 'UNKNOWN')
        for source_name, source_config in JOB_SOURCES.items()
    }
    by_country = {}
    for source_name, count in jobs_by_source:
        country = source_country_map.get(source_name, 'UNKNOWN')
        by_country[country] = by_country.get(country, 0) + count
    
    # Jobs by location (top 10)
    jobs_by_location = db.session.query(
        Job.location,
        func.count(Job.id).label('count')
    ).filter(
        Job.is_active == True,
        Job.location.isnot(None)
    ).group_by(Job.location).order_by(func.count(Job.id).desc()).limit(10).all()
    
    # Recent jobs (last 7 days)
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_jobs = Job.query.filter(
        Job.is_active == True,
        Job.pub_date >= seven_days_ago
    ).count()
    
    return jsonify({
        "total_jobs": total_jobs,
        "recent_jobs_7_days": recent_jobs,
        "by_source": [{"source": s, "count": c} for s, c in jobs_by_source],
        "by_country": [{"country": country, "count": count} for country, count in sorted(by_country.items())],
        "top_locations": [{"location": l, "count": c} for l, c in jobs_by_location]
    }), 200