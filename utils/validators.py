"""
Input validation helpers for forms and API requests.
"""
import re


def validate_email(email):
    """Validate email format. Returns (is_valid, error_message)."""
    if not email or not email.strip():
        return False, 'Email is required.'
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email.strip()):
        return False, 'Please enter a valid email address.'
    return True, None


def validate_password(password):
    """Validate password strength. Returns (is_valid, error_message)."""
    if not password:
        return False, 'Password is required.'
    if len(password) < 6:
        return False, 'Password must be at least 6 characters long.'
    if len(password.encode('utf-8')) > 72:
        return False, 'Password must be 72 bytes or fewer.'
    return True, None


def validate_reset_password(password):
    """Validate a reset password against the length limits of bcrypt."""
    if not password:
        return False, 'Password is required.'
    if len(password) < 8:
        return False, 'Password must be at least 8 characters long.'
    if len(password.encode('utf-8')) > 72:
        return False, 'Password must be 72 bytes or fewer.'
    if password.isspace():
        return False, 'Password cannot contain only whitespace.'
    return True, None


def validate_name(name):
    """Validate name is non-empty. Returns (is_valid, error_message)."""
    if not name or not name.strip():
        return False, 'Name is required.'
    if len(name.strip()) < 2:
        return False, 'Name must be at least 2 characters.'
    return True, None


def validate_roll_number(roll_number):
    """Validate roll number format. Returns (is_valid, error_message)."""
    if not roll_number or not roll_number.strip():
        return False, 'Roll number is required.'
    return True, None
