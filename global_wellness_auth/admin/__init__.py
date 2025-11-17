"""Admin blueprint for managing knowledge base, feedback, and analytics."""
from flask import Blueprint

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

from admin import routes

