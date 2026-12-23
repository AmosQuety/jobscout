from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.extensions import limiter


def optional_jwt():
    """
    Decorator that attempts JWT verification but does not require it.
    If a valid JWT is present, get_jwt_identity() will return the user ID.
    If no JWT or an invalid one is present, get_jwt_identity() returns None.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                verify_jwt_in_request(optional=True)
            except Exception:
                pass
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def admin_required(fn):
    """
    Decorator that checks the current user has is_admin=True.
    Must be used after @jwt_required().
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        from app.models import User, db
        try:
            user_id = int(get_jwt_identity())
        except (TypeError, ValueError):
            return jsonify({'error': 'Admin privilege required'}), 403
        user = db.session.get(User, user_id)
        if not user or not user.is_admin:
            return jsonify({'error': 'Admin privilege required'}), 403
        return fn(*args, **kwargs)
    return wrapper
