"""Admin services for analytics and statistics."""
from typing import Dict, Any, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy import func, desc
from models import ConversationLog, Feedback
from extensions import db


def get_summary_stats() -> Dict[str, Any]:
    """
    Get summary statistics for the admin dashboard.
    
    Returns:
        Dictionary with summary statistics
    """
    total_conversations = ConversationLog.query.count()
    total_messages = ConversationLog.query.count()  # Each log entry is one exchange
    total_feedback = Feedback.query.count()
    
    # Calculate average rating
    avg_rating_result = db.session.query(func.avg(Feedback.rating)).scalar()
    avg_rating = round(avg_rating_result, 2) if avg_rating_result else 0.0
    
    # Count distinct symptoms
    distinct_symptoms = db.session.query(
        func.count(func.distinct(ConversationLog.symptom))
    ).filter(ConversationLog.symptom.isnot(None)).scalar() or 0
    
    return {
        'total_conversations': total_conversations,
        'total_messages': total_messages,
        'total_feedback': total_feedback,
        'average_rating': avg_rating,
        'distinct_symptoms': distinct_symptoms
    }


def get_conversations_by_day(days: int = 30) -> List[Dict[str, Any]]:
    """
    Get conversation counts grouped by day.
    
    Args:
        days: Number of days to look back (default: 30)
        
    Returns:
        List of dictionaries with 'date' and 'count' keys
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # SQLite-compatible date extraction
    # For SQLite, use strftime; for PostgreSQL/MySQL, use DATE()
    from sqlalchemy import case, cast, String
    
    # Try to detect database type and use appropriate function
    db_type = db.engine.dialect.name
    
    if db_type == 'sqlite':
        # SQLite uses strftime
        date_expr = func.strftime('%Y-%m-%d', ConversationLog.created_at)
    else:
        # PostgreSQL/MySQL use DATE()
        date_expr = func.date(ConversationLog.created_at)
    
    results = db.session.query(
        date_expr.label('date'),
        func.count(ConversationLog.id).label('count')
    ).filter(
        ConversationLog.created_at >= cutoff_date
    ).group_by(
        date_expr
    ).order_by(
        date_expr
    ).all()
    
    return [
        {
            'date': result.date if result.date else None,
            'count': result.count
        }
        for result in results
    ]


def get_top_symptoms(limit: int = 5) -> List[Dict[str, Any]]:
    """
    Get top symptoms by conversation count.
    
    Args:
        limit: Maximum number of symptoms to return
        
    Returns:
        List of dictionaries with 'symptom' and 'count' keys
    """
    results = db.session.query(
        ConversationLog.symptom,
        func.count(ConversationLog.id).label('count')
    ).filter(
        ConversationLog.symptom.isnot(None)
    ).group_by(
        ConversationLog.symptom
    ).order_by(
        desc('count')
    ).limit(limit).all()
    
    return [
        {
            'symptom': result.symptom,
            'count': result.count
        }
        for result in results
    ]


def get_recent_feedback(limit: int = 50) -> List[Dict[str, Any]]:
    """
    Get recent feedback entries.
    
    Args:
        limit: Maximum number of entries to return
        
    Returns:
        List of feedback dictionaries
    """
    feedback_entries = Feedback.query.order_by(
        desc(Feedback.created_at)
    ).limit(limit).all()
    
    return [entry.to_dict() for entry in feedback_entries]

