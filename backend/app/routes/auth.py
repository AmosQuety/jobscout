from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
)
from marshmallow import Schema, fields, validate, ValidationError

from app.models import db, User
from app.extensions import limiter

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')


# ==========================================
# VALIDATION SCHEMAS
# ==========================================

class RegisterSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=8))
    first_name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    last_name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True)


class UpdateProfileSchema(Schema):
    first_name = fields.Str(validate=validate.Length(min=1, max=100))
    last_name = fields.Str(validate=validate.Length(min=1, max=100))
    password = fields.Str(validate=validate.Length(min=8))


# ==========================================
# ENDPOINTS
# ==========================================

@auth_bp.route('/register', methods=['POST'])
@limiter.limit("10 per hour")
def register():
    """
    Register a new user.
    Body: { email, password, first_name, last_name }
    """
    try:
        data = RegisterSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    # Check duplicate email
    if User.query.filter_by(email=data['email'].lower()).first():
        return jsonify({"error": "An account with this email already exists"}), 409

    try:
        user = User(
            email=data['email'].lower(),
            first_name=data['first_name'],
            last_name=data['last_name'],
        )
        user.set_password(data['password'])

        db.session.add(user)
        db.session.commit()

        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))

        return jsonify({
            "message": "Account created successfully",
            "user": user.to_dict(),
            "access_token": access_token,
            "refresh_token": refresh_token,
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Registration failed", "message": str(e)}), 500


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("20 per hour")
def login():
    """
    Log in and receive JWT tokens.
    Body: { email, password }
    """
    try:
        data = LoginSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    user = User.query.filter_by(email=data['email'].lower()).first()

    if not user or not user.check_password(data['password']):
        return jsonify({"error": "Invalid email or password"}), 401

    if not user.is_active:
        return jsonify({"error": "Account is deactivated"}), 403

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify({
        "message": "Login successful",
        "user": user.to_dict(),
        "access_token": access_token,
        "refresh_token": refresh_token,
    }), 200


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """
    Exchange a refresh token for a new access token.
    """
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user or not user.is_active:
        return jsonify({"error": "User not found or deactivated"}), 401

    new_access_token = create_access_token(identity=user_id)
    return jsonify({"access_token": new_access_token}), 200


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """
    Get the current user's profile.
    """
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    profile = user.to_dict()
    profile['saved_jobs_count'] = user.saved_jobs.count()
    profile['applications_count'] = user.applications.count()

    return jsonify({"user": profile}), 200


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """
    Update the current user's profile.
    Body: { first_name?, last_name?, password? }
    """
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    try:
        data = UpdateProfileSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    try:
        if 'first_name' in data:
            user.first_name = data['first_name']
        if 'last_name' in data:
            user.last_name = data['last_name']
        if 'password' in data:
            user.set_password(data['password'])

        db.session.commit()
        return jsonify({"message": "Profile updated", "user": user.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to update profile", "message": str(e)}), 500


@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit("5 per hour")
def forgot_password():
    """Send password reset email (stub — ready for mail provider integration)."""
    data = request.get_json() or {}
    email = data.get('email', '').lower().strip()
    # Always return 200 to prevent email enumeration
    # TODO: Generate a reset token, store in DB, send email via Resend/Mailgun
    return jsonify({"message": "If that email exists, a reset link has been sent."}), 200


@auth_bp.route('/reset-password', methods=['POST'])
@limiter.limit("10 per hour")
def reset_password():
    """Reset password using a token (stub)."""
    # TODO: Validate token from DB, update password, invalidate token
    return jsonify({"message": "Password reset — not yet implemented."}), 501
