"""Admin routes for managing knowledge base, feedback, and analytics."""
import logging
from functools import wraps
from pathlib import Path
from flask import render_template, request, jsonify, redirect, url_for, flash, current_app, abort
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import User, Feedback
from conversation.kb_service import HealthKB
from admin.services import get_summary_stats, get_conversations_by_day, get_top_symptoms, get_recent_feedback
from extensions import db

logger = logging.getLogger(__name__)

# Determine KB path
KB_PATH = Path(__file__).resolve().parents[1] / "conversation" / "health_kb.json"


def admin_required(fn):
    """Decorator to require admin access."""
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity()
        if not user_id:
            abort(403)
        
        user = User.query.get(int(user_id))
        if not user or not getattr(user, 'is_admin', False):
            abort(403)
        
        return fn(*args, **kwargs)
    return wrapper


@admin_required
def dashboard():
    """Admin dashboard page."""
    stats = get_summary_stats()
    return render_template('admin/dashboard.html', stats=stats)


@admin_required
def kb_list():
    """List all knowledge base entries."""
    try:
        kb = HealthKB(KB_PATH)
        entries = []
        for key in kb.list_all_keys():
            entry = kb.get_entry(key)
            if entry:
                has_hindi = bool(entry.get('hi'))
                entries.append({
                    'key': key,
                    'category': entry.get('category', 'unknown'),
                    'has_hindi': has_hindi,
                    'self_care_count': len(entry.get('self_care', []))
                })
        
        entries.sort(key=lambda x: x['key'])
        return render_template('admin/kb_list.html', entries=entries)
    except Exception as e:
        logger.error(f"Error loading KB list: {e}")
        flash('Error loading knowledge base entries.', 'error')
        return render_template('admin/kb_list.html', entries=[])


@admin_required
def kb_edit(key: str):
    """Edit a knowledge base entry."""
    kb = HealthKB(KB_PATH)
    entry = kb.get_entry(key)
    
    if not entry:
        flash(f'Entry "{key}" not found.', 'error')
        return redirect(url_for('admin.kb_list'))
    
    if request.method == 'POST':
        try:
            # Parse form data
            category = request.form.get('category', '').strip()
            common_causes = [c.strip() for c in request.form.get('common_causes', '').split('\n') if c.strip()]
            self_care = [c.strip() for c in request.form.get('self_care', '').split('\n') if c.strip()]
            red_flags = [c.strip() for c in request.form.get('red_flags', '').split('\n') if c.strip()]
            disclaimer = request.form.get('disclaimer', '').strip()
            
            # Hindi fields
            hi_self_care = [c.strip() for c in request.form.get('hi_self_care', '').split('\n') if c.strip()]
            hi_red_flags = [c.strip() for c in request.form.get('hi_red_flags', '').split('\n') if c.strip()]
            hi_disclaimer = request.form.get('hi_disclaimer', '').strip()
            
            # Build entry data
            entry_data = {
                'category': category,
                'common_causes': common_causes,
                'self_care': self_care,
                'red_flags': red_flags,
                'disclaimer': disclaimer
            }
            
            # Add Hindi section if any Hindi content exists
            if hi_self_care or hi_red_flags or hi_disclaimer:
                entry_data['hi'] = {}
                if hi_self_care:
                    entry_data['hi']['self_care'] = hi_self_care
                if hi_red_flags:
                    entry_data['hi']['red_flags'] = hi_red_flags
                if hi_disclaimer:
                    entry_data['hi']['disclaimer'] = hi_disclaimer
            
            # Save entry
            if kb.save_entry(key, entry_data):
                flash(f'Entry "{key}" updated successfully.', 'success')
                return redirect(url_for('admin.kb_list'))
            else:
                flash('Error saving entry.', 'error')
        except Exception as e:
            logger.error(f"Error updating KB entry: {e}")
            flash('Error updating entry.', 'error')
    
    # Format entry for display in textarea
    entry_display = {
        'category': entry.get('category', ''),
        'common_causes': '\n'.join(entry.get('common_causes', [])),
        'self_care': '\n'.join(entry.get('self_care', [])),
        'red_flags': '\n'.join(entry.get('red_flags', [])),
        'disclaimer': entry.get('disclaimer', '')
    }
    
    hi = entry.get('hi', {})
    entry_display['hi_self_care'] = '\n'.join(hi.get('self_care', []))
    entry_display['hi_red_flags'] = '\n'.join(hi.get('red_flags', []))
    entry_display['hi_disclaimer'] = hi.get('disclaimer', '')
    
    return render_template('admin/kb_edit.html', key=key, entry=entry_display)


@admin_required
def kb_create():
    """Create a new knowledge base entry."""
    if request.method == 'POST':
        try:
            key = request.form.get('key', '').strip().lower()
            
            if not key:
                flash('Key is required.', 'error')
                return render_template('admin/kb_create.html')
            
            kb = HealthKB(KB_PATH)
            
            # Check if key already exists
            if kb.get_entry(key):
                flash(f'Entry "{key}" already exists.', 'error')
                return render_template('admin/kb_create.html')
            
            # Parse form data (same as edit)
            category = request.form.get('category', '').strip()
            common_causes = [c.strip() for c in request.form.get('common_causes', '').split('\n') if c.strip()]
            self_care = [c.strip() for c in request.form.get('self_care', '').split('\n') if c.strip()]
            red_flags = [c.strip() for c in request.form.get('red_flags', '').split('\n') if c.strip()]
            disclaimer = request.form.get('disclaimer', '').strip()
            
            # Hindi fields
            hi_self_care = [c.strip() for c in request.form.get('hi_self_care', '').split('\n') if c.strip()]
            hi_red_flags = [c.strip() for c in request.form.get('hi_red_flags', '').split('\n') if c.strip()]
            hi_disclaimer = request.form.get('hi_disclaimer', '').strip()
            
            # Build entry data
            entry_data = {
                'category': category,
                'common_causes': common_causes,
                'self_care': self_care,
                'red_flags': red_flags,
                'disclaimer': disclaimer
            }
            
            # Add Hindi section if any Hindi content exists
            if hi_self_care or hi_red_flags or hi_disclaimer:
                entry_data['hi'] = {}
                if hi_self_care:
                    entry_data['hi']['self_care'] = hi_self_care
                if hi_red_flags:
                    entry_data['hi']['red_flags'] = hi_red_flags
                if hi_disclaimer:
                    entry_data['hi']['disclaimer'] = hi_disclaimer
            
            # Save entry
            if kb.save_entry(key, entry_data):
                flash(f'Entry "{key}" created successfully.', 'success')
                return redirect(url_for('admin.kb_list'))
            else:
                flash('Error saving entry.', 'error')
        except Exception as e:
            logger.error(f"Error creating KB entry: {e}")
            flash('Error creating entry.', 'error')
    
    return render_template('admin/kb_create.html')


@admin_required
def kb_delete(key: str):
    """Delete a knowledge base entry."""
    if request.method == 'POST':
        try:
            kb = HealthKB(KB_PATH)
            if kb.delete_entry(key):
                flash(f'Entry "{key}" deleted successfully.', 'success')
            else:
                flash('Error deleting entry.', 'error')
        except Exception as e:
            logger.error(f"Error deleting KB entry: {e}")
            flash('Error deleting entry.', 'error')
    
    return redirect(url_for('admin.kb_list'))


@admin_required
def feedback_list():
    """List all feedback entries."""
    feedback_entries = get_recent_feedback(limit=100)
    
    # Enrich with user email and name if available
    for entry in feedback_entries:
        if entry.get('user_id'):
            user = User.query.get(entry['user_id'])
            if user:
                entry['user_email'] = user.email
                entry['user_name'] = user.name or user.email
            else:
                entry['user_email'] = None
                entry['user_name'] = None
        else:
            entry['user_email'] = None
            entry['user_name'] = None
    
    return render_template('admin/feedback_list.html', feedback_entries=feedback_entries)


# API endpoints for dashboard charts
@admin_required
def api_stats_summary():
    """API endpoint for summary statistics."""
    try:
        stats = get_summary_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting summary stats: {e}")
        return jsonify({'error': 'Error fetching statistics'}), 500


@admin_required
def api_stats_conversations_by_day():
    """API endpoint for conversations by day."""
    try:
        days = request.args.get('days', 30, type=int)
        data = get_conversations_by_day(days=days)
        return jsonify(data), 200
    except Exception as e:
        logger.error(f"Error getting conversations by day: {e}")
        return jsonify({'error': 'Error fetching data'}), 500


@admin_required
def api_stats_top_symptoms():
    """API endpoint for top symptoms."""
    try:
        limit = request.args.get('limit', 5, type=int)
        data = get_top_symptoms(limit=limit)
        return jsonify(data), 200
    except Exception as e:
        logger.error(f"Error getting top symptoms: {e}")
        return jsonify({'error': 'Error fetching data'}), 500


# Import blueprint at the end to avoid circular imports
from admin import admin_bp

# Register routes
admin_bp.route('/', methods=['GET'])(dashboard)
admin_bp.route('/kb', methods=['GET'])(kb_list)
admin_bp.route('/kb/<key>/edit', methods=['GET', 'POST'])(kb_edit)
admin_bp.route('/kb/create', methods=['GET', 'POST'])(kb_create)
admin_bp.route('/kb/<key>/delete', methods=['POST'])(kb_delete)
admin_bp.route('/feedback', methods=['GET'])(feedback_list)
admin_bp.route('/api/stats/summary', methods=['GET'])(api_stats_summary)
admin_bp.route('/api/stats/conversations_by_day', methods=['GET'])(api_stats_conversations_by_day)
admin_bp.route('/api/stats/top_symptoms', methods=['GET'])(api_stats_top_symptoms)

