"""
Authentication service — handles user registration and login logic.
"""
import logging
from models.user import User
from extensions import db

logger = logging.getLogger(__name__)


def register_user(name, email, password, role='teacher'):
    """
    Register a new teacher/admin account.
    First registered user automatically becomes admin.
    Returns (user, error_message).
    """
    # Check if email already exists
    existing = User.query.filter_by(email=email).first()
    if existing:
        return None, 'Email already registered.'

    # First user in the system becomes admin
    user_count = User.query.count()
    if user_count == 0:
        role = 'admin'
        logger.info(f'First user {email} registered as admin.')

    user = User(name=name, email=email, role=role)
    user.set_password(password)

    db.session.add(user)
    db.session.commit()
    logger.info(f'User registered: {email} as {role}')
    return user, None


def authenticate_user(email, password):
    """
    Validate credentials and return user if valid.
    Returns (user, error_message).
    """
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        logger.warning(f'Failed login attempt for: {email}')
        return None, 'Invalid email or password.'
    logger.info(f'User logged in: {email}')
    return user, None
