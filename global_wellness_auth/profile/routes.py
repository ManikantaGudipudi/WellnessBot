"""Profile routes."""
from flask import Blueprint, request, jsonify, render_template
from flask_jwt_extended import jwt_required, get_jwt_identity
from extensions import db
from models import User
from auth.validators import validate_age_group, validate_language

profile_bp = Blueprint('profile', __name__, url_prefix='/profile')


@profile_bp.route('', methods=['GET'])
def profile_page():
    """Render profile page."""
    return render_template('profile/profile.html')


@profile_bp.route('/api/me', methods=['GET'])
@jwt_required()
def api_get_profile():
    """API endpoint to get current user profile."""
    user_id = get_jwt_identity()
    # Convert string ID back to integer for database query
    user = User.query.get(int(user_id))
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify(user.to_dict()), 200


@profile_bp.route('/api/me', methods=['PUT'])
@jwt_required()
def api_update_profile():
    """API endpoint to update current user profile."""
    if not request.is_json:
        return jsonify({'error': 'Content-Type must be application/json'}), 400
    
    user_id = get_jwt_identity()
    # Convert string ID back to integer for database query
    user = User.query.get(int(user_id))
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    errors = {}
    
    # Validate and update name
    if 'name' in data:
        user.name = data['name'].strip() if data['name'] else None
    
    # Validate and update age_group
    if 'age_group' in data:
        age_group = data['age_group'] if data['age_group'] else None
        is_valid, error = validate_age_group(age_group)
        if not is_valid:
            errors['age_group'] = error
        else:
            user.age_group = age_group
    
    # Validate and update preferred_language
    if 'preferred_language' in data:
        language = data['preferred_language']
        is_valid, error = validate_language(language)
        if not is_valid:
            errors['preferred_language'] = error
        else:
            user.preferred_language = language
    
    if errors:
        return jsonify({'error': 'Validation failed', 'errors': errors}), 400
    
    try:
        db.session.commit()
        return jsonify(user.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Update failed', 'details': str(e)}), 500

