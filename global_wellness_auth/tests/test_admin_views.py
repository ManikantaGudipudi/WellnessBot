"""Tests for admin views and functionality."""
import pytest
import json
from models import User, ConversationLog, Feedback
from extensions import db


@pytest.fixture
def admin_user(app, client):
    """Create an admin user for testing."""
    with app.app_context():
        user = User(
            email='admin@test.com',
            name='Admin User',
            is_admin=True
        )
        user.set_password('testpass123')
        db.session.add(user)
        db.session.commit()
        return user


@pytest.fixture
def normal_user(app, client):
    """Create a normal (non-admin) user for testing."""
    with app.app_context():
        user = User(
            email='user@test.com',
            name='Normal User',
            is_admin=False
        )
        user.set_password('testpass123')
        db.session.add(user)
        db.session.commit()
        return user


@pytest.fixture
def sample_conversation_log(app, admin_user):
    """Create a sample conversation log."""
    with app.app_context():
        log = ConversationLog(
            user_id=admin_user.id,
            session_id='test_session_123',
            user_message='I have a headache',
            bot_response='Here are some tips...',
            symptom='headache'
        )
        db.session.add(log)
        db.session.commit()
        return log


@pytest.fixture
def sample_feedback(app, admin_user):
    """Create a sample feedback entry."""
    with app.app_context():
        feedback = Feedback(
            user_id=admin_user.id,
            session_id='test_session_123',
            rating=5,
            comment='Very helpful!'
        )
        db.session.add(feedback)
        db.session.commit()
        return feedback


def test_admin_dashboard_requires_auth(client):
    """Test that admin dashboard requires authentication."""
    response = client.get('/admin/')
    assert response.status_code == 401  # Unauthorized


def test_admin_dashboard_requires_admin(client, normal_user):
    """Test that admin dashboard requires admin privileges."""
    # Login as normal user
    response = client.post('/auth/api/login', json={
        'email': 'user@test.com',
        'password': 'testpass123'
    })
    assert response.status_code == 200
    token = response.get_json()['access_token']
    
    # Try to access admin dashboard
    response = client.get('/admin/', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 403  # Forbidden


def test_admin_dashboard_access(client, admin_user):
    """Test that admin can access dashboard."""
    # Login as admin
    response = client.post('/auth/api/login', json={
        'email': 'admin@test.com',
        'password': 'testpass123'
    })
    assert response.status_code == 200
    token = response.get_json()['access_token']
    
    # Access admin dashboard
    response = client.get('/admin/', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 200
    assert b'Admin Dashboard' in response.data


def test_admin_kb_list_access(client, admin_user):
    """Test that admin can access KB list."""
    # Login as admin
    response = client.post('/auth/api/login', json={
        'email': 'admin@test.com',
        'password': 'testpass123'
    })
    assert response.status_code == 200
    token = response.get_json()['access_token']
    
    # Access KB list
    response = client.get('/admin/kb', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 200
    assert b'Knowledge Base Management' in response.data


def test_admin_feedback_list_access(client, admin_user, sample_feedback):
    """Test that admin can access feedback list."""
    # Login as admin
    response = client.post('/auth/api/login', json={
        'email': 'admin@test.com',
        'password': 'testpass123'
    })
    assert response.status_code == 200
    token = response.get_json()['access_token']
    
    # Access feedback list
    response = client.get('/admin/feedback', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 200
    assert b'User Feedback' in response.data


def test_admin_api_stats_summary(client, admin_user, sample_conversation_log, sample_feedback):
    """Test admin stats summary API."""
    # Login as admin
    response = client.post('/auth/api/login', json={
        'email': 'admin@test.com',
        'password': 'testpass123'
    })
    assert response.status_code == 200
    token = response.get_json()['access_token']
    
    # Get stats
    response = client.get('/admin/api/stats/summary', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 200
    data = response.get_json()
    assert 'total_conversations' in data
    assert 'total_feedback' in data
    assert 'average_rating' in data


def test_feedback_api(client):
    """Test feedback submission API."""
    # Submit feedback (no auth required)
    response = client.post('/conversation/api/feedback', json={
        'session_id': 'test_session_123',
        'rating': 5,
        'comment': 'Great service!'
    })
    assert response.status_code == 201
    data = response.get_json()
    assert data['success'] is True


def test_feedback_api_validation(client):
    """Test feedback API validation."""
    # Missing session_id
    response = client.post('/conversation/api/feedback', json={
        'rating': 5
    })
    assert response.status_code == 400
    
    # Invalid rating
    response = client.post('/conversation/api/feedback', json={
        'session_id': 'test_session_123',
        'rating': 10  # Invalid (should be 1-5)
    })
    assert response.status_code == 400


def test_conversation_logging(client):
    """Test that conversations are logged."""
    # Send a message
    response = client.post('/conversation/api/message', json={
        'message': 'I have a headache'
    })
    assert response.status_code == 200
    data = response.get_json()
    assert 'session_id' in data
    assert 'logged' in data
    
    # Check that log was created (if we can access DB in test)
    # This would require app context and DB access

