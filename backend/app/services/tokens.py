"""Signed, expiring tokens for password reset and one-click unsubscribe.

No database table is needed: the token is signed with SECRET_KEY. A reset
token also carries a fingerprint of the current password hash, so it stops
working as soon as the password changes (single use).
"""
import hashlib
from typing import Optional

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.models import SavedSearch, User, db


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=salt)


def _pw_fingerprint(user: User) -> str:
    return hashlib.sha256((user.password_hash or '').encode()).hexdigest()[:16]


def make_reset_token(user: User) -> str:
    return _serializer('password-reset').dumps({'uid': user.id, 'pw': _pw_fingerprint(user)})


def user_from_reset_token(token: str) -> Optional[User]:
    max_age = current_app.config.get('PASSWORD_RESET_MAX_AGE', 3600)
    try:
        data = _serializer('password-reset').loads(token, max_age=max_age)
    except (SignatureExpired, BadSignature):
        return None
    user = db.session.get(User, data.get('uid'))
    if not user or not user.is_active or data.get('pw') != _pw_fingerprint(user):
        return None
    return user


def make_unsubscribe_token(search: SavedSearch) -> str:
    return _serializer('alert-unsubscribe').dumps({'sid': search.id, 'uid': search.user_id})


def search_from_unsubscribe_token(token: str) -> Optional[SavedSearch]:
    try:
        data = _serializer('alert-unsubscribe').loads(token, max_age=60 * 60 * 24 * 180)
    except (SignatureExpired, BadSignature):
        return None
    search = db.session.get(SavedSearch, data.get('sid'))
    if not search or search.user_id != data.get('uid'):
        return None
    return search
