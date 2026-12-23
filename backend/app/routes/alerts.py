# app/routes/alerts.py - Saved searches and email job alerts
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from marshmallow import Schema, ValidationError, fields, validate

from app.extensions import limiter
from app.models import ALERT_FREQUENCIES, SavedSearch, db
from app.services.search import active_jobs_query, apply_filters, clean_filters
from app.services.tokens import search_from_unsubscribe_token

alerts_bp = Blueprint('alerts', __name__, url_prefix='/api/v1/alerts')

MAX_ALERTS_PER_USER = 20


class AlertSchema(Schema):
    name = fields.Str(validate=validate.Length(min=1, max=120))
    filters = fields.Dict(keys=fields.Str(), values=fields.Raw())
    frequency = fields.Str(validate=validate.OneOf(ALERT_FREQUENCIES))


def _user_id() -> int:
    return int(get_jwt_identity())


def _default_name(filters: dict) -> str:
    parts = [filters.get('search'), filters.get('job_type'), filters.get('location'),
             filters.get('country'), 'Remote' if filters.get('remote') else None]
    name = ' · '.join(p for p in parts if p)
    return (name or 'All new jobs')[:120]


def _with_count(search: SavedSearch) -> dict:
    data = search.to_dict()
    data['matching_jobs'] = apply_filters(active_jobs_query(), search.filters or {}).count()
    return data


@alerts_bp.route('', methods=['GET'])
@jwt_required()
def list_alerts():
    searches = (SavedSearch.query.filter_by(user_id=_user_id())
                .order_by(SavedSearch.created_at.desc()).all())
    return jsonify({'alerts': [_with_count(s) for s in searches]}), 200


@alerts_bp.route('', methods=['POST'])
@jwt_required()
@limiter.limit("30 per hour")
def create_alert():
    try:
        data = AlertSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    user_id = _user_id()
    if SavedSearch.query.filter_by(user_id=user_id).count() >= MAX_ALERTS_PER_USER:
        return jsonify({"error": f"You can have up to {MAX_ALERTS_PER_USER} alerts"}), 400

    filters = clean_filters(data.get('filters') or {})
    duplicate = next(
        (s for s in SavedSearch.query.filter_by(user_id=user_id) if (s.filters or {}) == filters),
        None,
    )
    if duplicate:
        return jsonify({"error": "You already have an alert for this search",
                        "alert": duplicate.to_dict()}), 409

    search = SavedSearch(
        user_id=user_id,
        name=(data.get('name') or _default_name(filters)).strip(),
        filters=filters,
        frequency=data.get('frequency', 'daily'),
    )
    db.session.add(search)
    db.session.commit()
    return jsonify({"message": "Alert created", "alert": _with_count(search)}), 201


@alerts_bp.route('/<int:alert_id>', methods=['PUT'])
@jwt_required()
def update_alert(alert_id):
    search = SavedSearch.query.filter_by(id=alert_id, user_id=_user_id()).first()
    if not search:
        return jsonify({"error": "Alert not found"}), 404
    try:
        data = AlertSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400
    if 'name' in data:
        search.name = data['name'].strip()
    if 'filters' in data:
        search.filters = clean_filters(data['filters'])
    if 'frequency' in data:
        search.frequency = data['frequency']
    db.session.commit()
    return jsonify({"message": "Alert updated", "alert": _with_count(search)}), 200


@alerts_bp.route('/<int:alert_id>', methods=['DELETE'])
@jwt_required()
def delete_alert(alert_id):
    search = SavedSearch.query.filter_by(id=alert_id, user_id=_user_id()).first()
    if not search:
        return jsonify({"error": "Alert not found"}), 404
    db.session.delete(search)
    db.session.commit()
    return jsonify({"message": "Alert deleted"}), 200


@alerts_bp.route('/unsubscribe', methods=['POST'])
@limiter.limit("30 per hour")
def unsubscribe():
    """One-click stop from the link in an alert email (no sign-in needed)."""
    token = (request.get_json(silent=True) or {}).get('token', '')
    search = search_from_unsubscribe_token(token)
    if not search:
        return jsonify({"error": "This link is invalid or has expired"}), 400
    search.frequency = 'off'
    db.session.commit()
    return jsonify({"message": f'Alert "{search.name}" is switched off', "alert": search.to_dict()}), 200
