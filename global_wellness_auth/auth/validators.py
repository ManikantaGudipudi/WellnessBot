"""Validation utilities for authentication."""
import re
from typing import Tuple, Optional
from models import User


def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """Validate email format."""
    if not email:
        return False, "Email is required"
    
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "Invalid email format"
    
    return True, None


def validate_password(password: str) -> Tuple[bool, Optional[str]]:
    """Validate password strength."""
    if not password:
        return False, "Password is required"
    
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    return True, None


def validate_age_group(age_group: Optional[str]) -> Tuple[bool, Optional[str]]:
    """Validate age group value."""
    if age_group is None:
        return True, None
    
    if age_group not in User.ALLOWED_AGE_GROUPS:
        return False, f"Age group must be one of: {', '.join(User.ALLOWED_AGE_GROUPS)}"
    
    return True, None


def validate_language(language: Optional[str]) -> Tuple[bool, Optional[str]]:
    """Validate preferred language value."""
    if language is None:
        return True, None
    
    if language not in User.ALLOWED_LANGUAGES:
        return False, f"Preferred language must be one of: {', '.join(User.ALLOWED_LANGUAGES)}"
    
    return True, None


def validate_registration_data(data: dict) -> Tuple[bool, Optional[str], Optional[dict]]:
    """Validate all registration fields."""
    errors = {}
    
    # Email validation
    email = data.get('email', '').strip()
    is_valid, error = validate_email(email)
    if not is_valid:
        errors['email'] = error
    
    # Password validation
    password = data.get('password', '')
    is_valid, error = validate_password(password)
    if not is_valid:
        errors['password'] = error
    
    # Confirm password
    confirm_password = data.get('confirm_password', '')
    if password != confirm_password:
        errors['confirm_password'] = "Passwords do not match"
    
    # Age group validation
    age_group = data.get('age_group')
    if age_group:
        is_valid, error = validate_age_group(age_group)
        if not is_valid:
            errors['age_group'] = error
    
    # Language validation
    preferred_language = data.get('preferred_language', 'en')
    is_valid, error = validate_language(preferred_language)
    if not is_valid:
        errors['preferred_language'] = error
    
    if errors:
        return False, "Validation failed", errors
    
    return True, None, None


def validate_login_data(data: dict) -> Tuple[bool, Optional[str]]:
    """Validate login fields."""
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    if not email:
        return False, "Email is required"
    
    if not password:
        return False, "Password is required"
    
    return True, None

