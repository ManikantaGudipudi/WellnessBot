"""Conversation routes for chatbot integration."""
import logging
import secrets
import uuid
from flask import Blueprint, request, jsonify, render_template, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from conversation.rasa_client import RasaClient, RasaClientError
from models import User, ConversationLog, Feedback
from extensions import db

logger = logging.getLogger(__name__)

conversation_bp = Blueprint('conversation', __name__, url_prefix='/conversation')

# Rasa client will be initialized per request to get current app config
def get_rasa_client():
    """Get Rasa client with current app configuration."""
    base_url = current_app.config.get('RASA_BASE_URL', 'http://localhost:5005')
    return RasaClient(base_url=base_url)


def get_sender_id() -> str:
    """
    Get or generate a sender ID for the conversation session.
    
    If user is authenticated, use their user ID. Otherwise, generate a session ID.
    
    Returns:
        str: Sender ID for Rasa conversation tracking
    """
    try:
        # Try to get current user from JWT
        jwt_data = get_jwt()
        if jwt_data:
            user_id = get_jwt_identity()
            if user_id:
                return f"user_{user_id}"
    except Exception:
        # User is not authenticated or JWT is invalid
        pass
    
    # Generate session ID from session or create new one
    session_id = request.cookies.get('session_id')
    if not session_id:
        session_id = f"anon_{secrets.token_urlsafe(16)}"
    
    return session_id


def get_user_language() -> str:
    """
    Get user's preferred language from JWT or default to 'en'.
    
    Returns:
        str: Language code ('en' or 'hi')
    """
    try:
        # Try to get current user from JWT
        jwt_data = get_jwt()
        if jwt_data:
            user_id = get_jwt_identity()
            if user_id:
                # Get user from database
                user = User.query.get(int(user_id))
                if user and user.preferred_language:
                    return user.preferred_language
    except Exception:
        # User is not authenticated or JWT is invalid
        pass
    
    # Default to English
    return "en"


@conversation_bp.route('/chat', methods=['GET'])
def chat_page():
    """Render the chat interface page."""
    return render_template('conversation/chat.html')


@conversation_bp.route('/api/message', methods=['POST'])
def api_message():
    """
    API endpoint to send a message to the chatbot.
    
    Expected JSON body:
        {
            "message": "user message text",
            "session_id": "optional session id"
        }
    
    Returns:
        JSON response with bot messages, session_id, and logged status
    """
    if not request.is_json:
        return jsonify({
            "error": "Content-Type must be application/json"
        }), 400
    
    data = request.get_json()
    message = data.get('message', '').strip()
    session_id = data.get('session_id', '').strip()
    
    if not message:
        return jsonify({
            "error": "Message cannot be empty",
            "messages": []
        }), 400
    
    # Generate or use provided session_id
    if not session_id:
        session_id = str(uuid.uuid4())
    
    # Get user ID if authenticated
    user_id = None
    try:
        jwt_data = get_jwt()
        if jwt_data:
            user_id = get_jwt_identity()
            if user_id:
                user_id = int(user_id)
    except Exception:
        pass
    
    # Get sender ID (authenticated user or anonymous session)
    try:
        sender_id = get_sender_id()
    except Exception as e:
        logger.warning(f"Error getting sender ID: {e}")
        sender_id = f"anon_{secrets.token_urlsafe(16)}"
    
    # Get user's preferred language
    user_language = get_user_language()
    
    # Send message to Rasa with preferred_language
    try:
        rasa_client = get_rasa_client()
        bot_messages = rasa_client.send_message(sender_id, message, preferred_language=user_language)
        
        # Combine bot messages into a single text string
        bot_response_text = "\n".join([
            msg.get('text', '') for msg in bot_messages if msg.get('type') == 'text'
        ])
        
        # Extract intent and symptom from Rasa response if available
        # Note: Rasa REST API doesn't return intent/symptom directly in the response
        # We would need to parse it from the tracker or use a separate endpoint
        intent = None
        symptom = None
        
        # Try to extract symptom from user message using simple keyword matching
        # This is a fallback - ideally Rasa would provide this via tracker API
        message_lower = message.lower()
        symptom_keywords = {
            'headache': ['headache', 'head hurts', 'head pain', 'head ache', 'सिरदर्द', 'सिर में दर्द', 'माथे में दर्द'],
            'fever': ['fever', 'temperature', 'feverish', 'बुखार', 'तापमान', 'ज्वर'],
            'cold': ['cold', 'runny nose', 'congestion', 'ठंडा', 'जुकाम', 'नाक बह रही है', 'नाक बंद'],
            'sore_throat': ['sore throat', 'throat hurts', 'throat pain', 'गले में दर्द', 'गला खराब', 'गले में खराश'],
            'cough': ['cough', 'coughing', 'खांसी', 'खाँसी'],
            'stomach_pain': ['stomach pain', 'stomach ache', 'tummy ache', 'belly pain', 'abdominal pain', 'पेट दर्द', 'पेट में दर्द', 'उदर दर्द'],
            'nausea': ['nausea', 'nauseous', 'feeling sick', 'मतली', 'उल्टी जैसा लग रहा है', 'जी मिचलाना'],
            'burn': ['burn', 'burned', 'burning', 'जलन', 'जला हुआ'],
            'cut': ['cut', 'wound', 'bleeding', 'कट', 'घाव', 'चोट'],
            'muscle_pain': ['muscle pain', 'muscle ache', 'sore muscles', 'muscle soreness', 'मांसपेशियों में दर्द', 'मांसपेशी दर्द']
        }
        
        for symptom_key, keywords in symptom_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                symptom = symptom_key
                break
        
        # Log the conversation
        try:
            conversation_log = ConversationLog(
                user_id=user_id,
                session_id=session_id,
                user_message=message,
                bot_response=bot_response_text,
                intent=intent,
                symptom=symptom
            )
            db.session.add(conversation_log)
            db.session.commit()
            logged = True
        except Exception as e:
            logger.error(f"Error logging conversation: {e}")
            db.session.rollback()
            logged = False
        
        return jsonify({
            "session_id": session_id,
            "messages": bot_messages,
            "logged": logged
        }), 200
        
    except RasaClientError as e:
        logger.error(f"Rasa client error: {e}")
        # Return 503 with graceful fallback message
        fallback_message = "I'm sorry, but I'm having trouble connecting to the wellness assistant right now. " \
                          "Please try again in a moment, or contact a healthcare provider for immediate assistance."
        
        # Still try to log the error case
        try:
            conversation_log = ConversationLog(
                user_id=user_id,
                session_id=session_id,
                user_message=message,
                bot_response=fallback_message,
                intent=None,
                symptom=None
            )
            db.session.add(conversation_log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        
        return jsonify({
            "error": "Chatbot service is temporarily unavailable",
            "session_id": session_id,
            "messages": [
                {
                    "type": "text",
                    "text": fallback_message
                }
            ]
        }), 503
    except Exception as e:
        logger.error(f"Unexpected error in api_message: {e}")
        error_message = "I encountered an error processing your message. Please try again or contact support."
        
        # Try to log the error case
        try:
            conversation_log = ConversationLog(
                user_id=user_id,
                session_id=session_id,
                user_message=message,
                bot_response=error_message,
                intent=None,
                symptom=None
            )
            db.session.add(conversation_log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        
        return jsonify({
            "error": "An unexpected error occurred",
            "session_id": session_id,
            "messages": [
                {
                    "type": "text",
                    "text": error_message
                }
            ]
        }), 500


@conversation_bp.route('/api/feedback', methods=['POST'])
def api_feedback():
    """
    API endpoint to submit feedback on bot responses.
    
    Expected JSON body:
        {
            "session_id": "session id",
            "rating": 1-5,
            "comment": "optional comment text"
        }
    
    Returns:
        JSON response with success status
    """
    if not request.is_json:
        return jsonify({
            "error": "Content-Type must be application/json"
        }), 400
    
    data = request.get_json()
    session_id = data.get('session_id', '').strip()
    rating = data.get('rating')
    # Handle comment - it might be None, empty string, or missing
    comment_value = data.get('comment')
    if comment_value:
        comment = comment_value.strip() or None
    else:
        comment = None
    
    if not session_id:
        return jsonify({
            "error": "session_id is required"
        }), 400
    
    if rating is None:
        return jsonify({
            "error": "rating is required"
        }), 400
    
    try:
        rating = int(rating)
        if rating < 1 or rating > 5:
            return jsonify({
                "error": "rating must be between 1 and 5"
            }), 400
    except (ValueError, TypeError):
        return jsonify({
            "error": "rating must be a number between 1 and 5"
        }), 400
    
    # Get user ID if authenticated
    user_id = None
    try:
        jwt_data = get_jwt()
        if jwt_data:
            user_id = get_jwt_identity()
            if user_id:
                user_id = int(user_id)
    except Exception:
        pass
    
    # Create feedback entry
    try:
        feedback = Feedback(
            user_id=user_id,
            session_id=session_id,
            rating=rating,
            comment=comment
        )
        db.session.add(feedback)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Thank you for your feedback!"
        }), 201
        
    except Exception as e:
        logger.error(f"Error saving feedback: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to save feedback. Please try again."
        }), 500

