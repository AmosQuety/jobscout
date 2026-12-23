from flask import Blueprint, current_app, request, jsonify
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
from app.services.mailer import send_email
from app.services.tokens import make_reset_token, user_from_reset_token

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')


# ==========================================
# VALIDATION SCHEMAS
# ==========================================

class RegisterSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    first_name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    last_name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True)


class UpdateProfileSchema(Schema):
    first_name = fields.Str(validate=validate.Length(min=1, max=100))
    last_name = fields.Str(validate=validate.Length(min=1, max=100))
    password = fields.Str(validate=validate.Length(min=8, max=128))
    current_password = fields.Str()


class ForgotPasswordSchema(Schema):
    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    token = fields.Str(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))


class DeleteAccountSchema(Schema):
    password = fields.Str(required=True)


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
        current_app.logger.exception('register failed')
        return jsonify({"error": "Registration failed"}), 500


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
    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        return jsonify({"error": "User not found or deactivated"}), 401

    # The JWT subject must be a string; an int here broke every request made
    # with a refreshed token ("Subject must be a string").
    new_access_token = create_access_token(identity=str(user_id))
    return jsonify({"access_token": new_access_token}), 200


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """
    Get the current user's profile.
    """
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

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
    user = db.session.get(User, user_id)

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
            if not user.check_password(data.get('current_password') or ''):
                return jsonify({"error": "Your current password is incorrect"}), 400
            user.set_password(data['password'])

        db.session.commit()
        return jsonify({"message": "Profile updated", "user": user.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.exception('update_profile failed')
        return jsonify({"error": "Failed to update profile"}), 500


@auth_bp.route('/profile', methods=['DELETE'])
@jwt_required()
@limiter.limit("5 per hour")
def delete_account():
    """Delete the current user and everything saved under the account."""
    user = db.session.get(User, int(get_jwt_identity()))
    if not user:
        return jsonify({"error": "User not found"}), 404
    try:
        data = DeleteAccountSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400
    if not user.check_password(data['password']):
        return jsonify({"error": "Password is incorrect"}), 400
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Account deleted"}), 200


@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit("5 per hour")
def forgot_password():
    """Email a password reset link. Always answers the same way, so the
    response never reveals whether an address has an account."""
    generic = {"message": "If that email has an account, a reset link has been sent."}
    try:
        data = ForgotPasswordSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    user = User.query.filter_by(email=data['email'].lower().strip()).first()
    if user and user.is_active:
        token = make_reset_token(user)
        link = f"{current_app.config['FRONTEND_URL']}/reset-password?token={token}"
        minutes = current_app.config.get('PASSWORD_RESET_MAX_AGE', 3600) // 60
        send_email(
            user.email,
            'Reset your JobScout password',
            f"Hi {user.first_name},\n\nUse this link to choose a new JobScout password. "
            f"It works once and expires in {minutes} minutes:\n\n{link}\n\n"
            "If you didn't ask for this, you can ignore this email.",
        )
    return jsonify(generic), 200


@auth_bp.route('/reset-password', methods=['POST'])
@limiter.limit("10 per hour")
def reset_password():
    """Set a new password using the token from the reset email."""
    try:
        data = ResetPasswordSchema().load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "messages": err.messages}), 400

    user = user_from_reset_token(data['token'])
    if not user:
        return jsonify({"error": "This reset link is invalid or has expired"}), 400
    user.set_password(data['password'])
    db.session.commit()
    return jsonify({"message": "Password updated. You can sign in now."}), 200
