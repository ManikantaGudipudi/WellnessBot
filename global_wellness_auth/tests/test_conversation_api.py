"""Test suite for conversation API."""
import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from app import create_app
from conversation.rasa_client import RasaClient, RasaClientError


@pytest.fixture
def app():
    """Create and configure a test app."""
    app = create_app()
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['JWT_SECRET_KEY'] = 'test-jwt-secret-key'
    app.config['SECRET_KEY'] = 'test-secret-key'
    app.config['RASA_BASE_URL'] = 'http://localhost:5005'
    
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    """Create a test client."""
    return app.test_client()


def test_chat_page_renders(client):
    """Test that chat page renders successfully."""
    response = client.get('/conversation/chat')
    assert response.status_code == 200
    assert b'Wellness Assistant Chat' in response.data


def test_api_message_missing_json(client):
    """Test API message endpoint without JSON content type."""
    response = client.post('/conversation/api/message')
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data


def test_api_message_empty_message(client):
    """Test API message endpoint with empty message."""
    response = client.post(
        '/conversation/api/message',
        json={'message': ''},
        content_type='application/json'
    )
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data
    assert 'empty' in data['error'].lower()


@patch('conversation.routes.rasa_client')
def test_api_message_success(mock_rasa_client, client):
    """Test successful message sending to Rasa."""
    # Mock Rasa client response
    mock_rasa_client.send_message.return_value = [
        {'type': 'text', 'text': 'Hello! How can I help you?'}
    ]
    
    response = client.post(
        '/conversation/api/message',
        json={'message': 'Hello'},
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'messages' in data
    assert len(data['messages']) == 1
    assert data['messages'][0]['text'] == 'Hello! How can I help you?'
    
    # Verify Rasa client was called
    mock_rasa_client.send_message.assert_called_once()


@patch('conversation.routes.rasa_client')
def test_api_message_rasa_error(mock_rasa_client, client):
    """Test handling of Rasa client errors."""
    # Mock Rasa client error
    mock_rasa_client.send_message.side_effect = RasaClientError(
        'Rasa server is not responding'
    )
    
    response = client.post(
        '/conversation/api/message',
        json={'message': 'Hello'},
        content_type='application/json'
    )
    
    assert response.status_code == 503
    data = json.loads(response.data)
    assert 'messages' in data
    assert len(data['messages']) > 0
    assert 'unavailable' in data['messages'][0]['text'].lower() or \
           'trouble' in data['messages'][0]['text'].lower()


@patch('conversation.routes.rasa_client')
def test_api_message_multiple_responses(mock_rasa_client, client):
    """Test handling multiple bot responses."""
    mock_rasa_client.send_message.return_value = [
        {'type': 'text', 'text': 'First response'},
        {'type': 'text', 'text': 'Second response'}
    ]
    
    response = client.post(
        '/conversation/api/message',
        json={'message': 'Test message'},
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data['messages']) == 2
    assert data['messages'][0]['text'] == 'First response'
    assert data['messages'][1]['text'] == 'Second response'


def test_rasa_client_init():
    """Test RasaClient initialization."""
    client = RasaClient(base_url='http://test:5005', timeout=5)
    assert client.base_url == 'http://test:5005'
    assert client.timeout == 5
    assert client.webhook_url == 'http://test:5005/webhooks/rest/webhook'


def test_rasa_client_empty_message():
    """Test RasaClient with empty message."""
    client = RasaClient()
    with pytest.raises(RasaClientError, match='empty'):
        client.send_message('user123', '')


@patch('conversation.rasa_client.requests.post')
def test_rasa_client_success(mock_post):
    """Test successful Rasa client message sending."""
    # Mock successful response
    mock_response = Mock()
    mock_response.json.return_value = [
        {'text': 'Bot response'}
    ]
    mock_response.raise_for_status = Mock()
    mock_post.return_value = mock_response
    
    client = RasaClient()
    result = client.send_message('user123', 'Hello')
    
    assert len(result) == 1
    assert result[0]['text'] == 'Bot response'
    mock_post.assert_called_once()


@patch('conversation.rasa_client.requests.post')
def test_rasa_client_connection_error(mock_post):
    """Test RasaClient connection error handling."""
    import requests
    mock_post.side_effect = requests.exceptions.ConnectionError()
    
    client = RasaClient()
    with pytest.raises(RasaClientError, match='connect'):
        client.send_message('user123', 'Hello')


@patch('conversation.rasa_client.requests.post')
def test_rasa_client_timeout(mock_post):
    """Test RasaClient timeout handling."""
    import requests
    mock_post.side_effect = requests.exceptions.Timeout()
    
    client = RasaClient()
    with pytest.raises(RasaClientError, match='not responding'):
        client.send_message('user123', 'Hello')

