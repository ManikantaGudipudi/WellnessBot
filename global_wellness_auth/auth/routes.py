"""Authentication routes."""
from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from extensions import db
from models import User
from auth.validators import validate_registration_data, validate_login_data

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.route('/register', methods=['GET'])
def register_page():
    """Render registration page."""
    return render_template('auth/register.html')


@auth_bp.route('/register', methods=['POST'])
def register():
    """Handle registration form submission."""
    data = {
        'email': request.form.get('email', '').strip(),
        'password': request.form.get('password', ''),
        'confirm_password': request.form.get('confirm_password', ''),
        'name': request.form.get('name', '').strip() or None,
        'age_group': request.form.get('age_group') or None,
        'preferred_language': request.form.get('preferred_language', 'en')
    }
    
    is_valid, error_msg, errors = validate_registration_data(data)
    
    if not is_valid:
        for field, error in errors.items():
            flash(error, 'error')
        return render_template('auth/register.html', errors=errors, form_data=data), 400
    
    # Check if user already exists
    if User.query.filter_by(email=data['email']).first():
        flash('Email already registered', 'error')
        return render_template('auth/register.html', errors={'email': 'Email already registered'}, form_data=data), 400
    
    # Create user
    user = User(
        email=data['email'],
        name=data['name'],
        age_group=data['age_group'],
        preferred_language=data['preferred_language']
    )
    user.set_password(data['password'])
    
    try:
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('auth.login_page'))
    except Exception as e:
        db.session.rollback()
        flash('Registration failed. Please try again.', 'error')
        return render_template('auth/register.html', errors={'general': str(e)}, form_data=data), 500


@auth_bp.route('/api/register', methods=['POST'])
def api_register():
    """API endpoint for user registration."""
    if not request.is_json:
        return jsonify({'error': 'Content-Type must be application/json'}), 400
    
    data = request.get_json()
    
    is_valid, error_msg, errors = validate_registration_data(data)
    
    if not is_valid:
        return jsonify({'error': error_msg, 'errors': errors}), 400
    
    # Check if user already exists
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already registered'}), 400
    
    # Create user
    user = User(
        email=data['email'],
        name=data.get('name'),
        age_group=data.get('age_group'),
        preferred_language=data.get('preferred_language', 'en')
    )
    user.set_password(data['password'])
    
    try:
        db.session.add(user)
        db.session.commit()
        return jsonify({
            'message': 'User registered successfully',
            'user': {
                'id': user.id,
                'email': user.email,
                'preferred_language': user.preferred_language
            }
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Registration failed', 'details': str(e)}), 500


@auth_bp.route('/login', methods=['GET'])
def login_page():
    """Render login page."""
    return render_template('auth/login.html')


@auth_bp.route('/login', methods=['POST'])
def login():
    """Handle login form submission."""
    data = {
        'email': request.form.get('email', '').strip(),
        'password': request.form.get('password', '')
    }
    
    is_valid, error_msg = validate_login_data(data)
    
    if not is_valid:
        flash(error_msg, 'error')
        return render_template('auth/login.html', errors={'general': error_msg}, form_data=data), 400
    
    # Find user
    user = User.query.filter_by(email=data['email']).first()
    
    if not user or not user.check_password(data['password']):
        flash('Invalid email or password', 'error')
        return render_template('auth/login.html', errors={'general': 'Invalid email or password'}, form_data=data), 401
    
    # Create access token (identity must be a string)
    access_token = create_access_token(identity=str(user.id))
    
    # Store token in response and redirect
    response = redirect(url_for('profile.profile_page'))
    response.set_cookie('access_token', access_token, httponly=True, samesite='Lax')
    
    flash('Login successful!', 'success')
    return response


@auth_bp.route('/api/login', methods=['POST'])
def api_login():
    """API endpoint for user login."""
    if not request.is_json:
        return jsonify({'error': 'Content-Type must be application/json'}), 400
    
    data = request.get_json()
    
    is_valid, error_msg = validate_login_data(data)
    
    if not is_valid:
        return jsonify({'error': error_msg}), 400
    
    # Find user
    user = User.query.filter_by(email=data['email']).first()
    
    if not user or not user.check_password(data['password']):
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Create access token (identity must be a string)
    access_token = create_access_token(identity=str(user.id))
    
    return jsonify({
        'access_token': access_token,
        'user': {
            'id': user.id,
            'email': user.email,
            'preferred_language': user.preferred_language,
            'name': user.name,
            'age_group': user.age_group
        }
    }), 200


@auth_bp.route('/api/logout', methods=['POST'])
def api_logout():
    """API endpoint for logout (stateless)."""
    return jsonify({'message': 'Logged out successfully'}), 200


@auth_bp.route('/api/me', methods=['GET'])
@jwt_required()
def api_me():
    """API endpoint to get current user profile."""
    user_id = get_jwt_identity()
    # Convert string ID back to integer for database query
    user = User.query.get(int(user_id))
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify(user.to_dict()), 200

