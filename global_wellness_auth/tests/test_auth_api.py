"""Test suite for authentication API."""
import pytest
import json
from app import create_app
from extensions import db
from models import User
from config import Config


@pytest.fixture
def app():
    """Create and configure a test app."""
    app = create_app()
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['JWT_SECRET_KEY'] = 'test-jwt-secret-key'
    app.config['SECRET_KEY'] = 'test-secret-key'
    
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    """Create a test client."""
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    """Create a user and return auth headers."""
    # Register a test user
    response = client.post('/auth/api/register', 
                          json={
                              'email': 'test@example.com',
                              'password': 'testpassword123',
                              'confirm_password': 'testpassword123',
                              'preferred_language': 'en'
                          })
    
    # Login to get token
    response = client.post('/auth/api/login',
                          json={
                              'email': 'test@example.com',
                              'password': 'testpassword123'
                          })
    
    data = json.loads(response.data)
    token = data['access_token']
    
    return {'Authorization': f'Bearer {token}'}


def test_register_success(client):
    """Test successful user registration."""
    response = client.post('/auth/api/register',
                          json={
                              'email': 'newuser@example.com',
                              'password': 'password123',
                              'confirm_password': 'password123',
                              'name': 'Test User',
                              'age_group': '26-35',
                              'preferred_language': 'en'
                          })
    
    assert response.status_code == 201
    data = json.loads(response.data)
    assert 'user' in data
    assert data['user']['email'] == 'newuser@example.com'
    assert 'password' not in data['user']
    assert 'password_hash' not in data['user']
    
    # Verify user was created in database
    with client.application.app_context():
        user = User.query.filter_by(email='newuser@example.com').first()
        assert user is not None
        assert user.name == 'Test User'
        assert user.age_group == '26-35'


def test_register_duplicate_email(client):
    """Test registration with duplicate email."""
    # Register first user
    client.post('/auth/api/register',
               json={
                   'email': 'duplicate@example.com',
                   'password': 'password123',
                   'confirm_password': 'password123',
                   'preferred_language': 'en'
               })
    
    # Try to register again with same email
    response = client.post('/auth/api/register',
                          json={
                              'email': 'duplicate@example.com',
                              'password': 'password123',
                              'confirm_password': 'password123',
                              'preferred_language': 'en'
                          })
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data
    assert 'already registered' in data['error'].lower()


def test_register_invalid_password_length(client):
    """Test registration with password too short."""
    response = client.post('/auth/api/register',
                          json={
                              'email': 'shortpass@example.com',
                              'password': 'short',
                              'confirm_password': 'short',
                              'preferred_language': 'en'
                          })
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data
    assert 'password' in data.get('errors', {})


def test_register_password_mismatch(client):
    """Test registration with mismatched passwords."""
    response = client.post('/auth/api/register',
                          json={
                              'email': 'mismatch@example.com',
                              'password': 'password123',
                              'confirm_password': 'different123',
                              'preferred_language': 'en'
                          })
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data
    assert 'password' in data.get('errors', {}).get('confirm_password', '').lower() or \
           'match' in data.get('errors', {}).get('confirm_password', '').lower()


def test_login_success(client):
    """Test successful login."""
    # First register a user
    client.post('/auth/api/register',
               json={
                   'email': 'loginuser@example.com',
                   'password': 'password123',
                   'confirm_password': 'password123',
                   'preferred_language': 'en'
               })
    
    # Then login
    response = client.post('/auth/api/login',
                          json={
                              'email': 'loginuser@example.com',
                              'password': 'password123'
                          })
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'access_token' in data
    assert 'user' in data
    assert data['user']['email'] == 'loginuser@example.com'
    assert 'password' not in data['user']
    assert 'password_hash' not in data['user']


def test_login_invalid_password(client):
    """Test login with invalid password."""
    # First register a user
    client.post('/auth/api/register',
               json={
                   'email': 'invalidpass@example.com',
                   'password': 'correctpassword',
                   'confirm_password': 'correctpassword',
                   'preferred_language': 'en'
               })
    
    # Try to login with wrong password
    response = client.post('/auth/api/login',
                          json={
                              'email': 'invalidpass@example.com',
                              'password': 'wrongpassword'
                          })
    
    assert response.status_code == 401
    data = json.loads(response.data)
    assert 'error' in data


def test_login_nonexistent_user(client):
    """Test login with non-existent user."""
    response = client.post('/auth/api/login',
                          json={
                              'email': 'nonexistent@example.com',
                              'password': 'password123'
                          })
    
    assert response.status_code == 401
    data = json.loads(response.data)
    assert 'error' in data


def test_get_me_without_token(client):
    """Test accessing /auth/api/me without token."""
    response = client.get('/auth/api/me')
    
    assert response.status_code == 401


def test_get_me_with_valid_token(client, auth_headers):
    """Test accessing /auth/api/me with valid token."""
    response = client.get('/auth/api/me', headers=auth_headers)
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['email'] == 'test@example.com'
    assert 'password' not in data
    assert 'password_hash' not in data


def test_logout(client):
    """Test logout endpoint."""
    response = client.post('/auth/api/logout')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'message' in data
    assert 'logout' in data['message'].lower()

