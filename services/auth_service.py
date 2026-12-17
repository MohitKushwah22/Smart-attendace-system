"""
Authentication service — handles user registration and login logic.
"""
import logging
from sqlalchemy import func
from models.user import User
from models.student import Student
from models.student_account import StudentAccount
from extensions import db

logger = logging.getLogger(__name__)


def register_user(name, email, password, role='teacher'):
    """
    Register a new teacher/admin account.
    First registered user automatically becomes admin.
    Returns (user, error_message).
    """
    email = email.strip()
    normalized_email = email.lower()
    existing = User.query.filter(
        func.lower(User.email) == normalized_email
    ).first()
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
    normalized_email = email.strip().lower()
    user = User.query.filter(
        func.lower(User.email) == normalized_email
    ).first()
    if not user or not user.check_password(password):
        logger.warning(f'Failed login attempt for: {email}')
        return None, 'Invalid email or password.'
    logger.info(f'User logged in: {email}')
    return user, None


def authenticate_student(roll_number, password):
    """Authenticate a student using their roll number and provisioned account."""
    normalized_roll = roll_number.strip().casefold()
    account = StudentAccount.query.join(Student).filter(
        func.lower(Student.roll_number) == normalized_roll
    ).first()
    if not account or not account.check_password(password):
        logger.warning('Failed student login attempt.')
        return None, 'Invalid roll number or password.'
    logger.info('Student logged in: student_id=%s', account.student_id)
    return account, None
