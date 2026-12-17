"""
User model — represents Teacher and Admin accounts.
"""
import logging

from extensions import db, bcrypt
from flask_login import UserMixin

logger = logging.getLogger(__name__)


class User(UserMixin, db.Model):
    """Teacher/Admin user account for the system."""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='teacher')  # 'admin' or 'teacher'

    # Relationships
    subjects = db.relationship('Subject', backref='teacher', lazy='dynamic')
    timetable_slots = db.relationship('TimetableSlot', backref='teacher', lazy='dynamic')
    lectures = db.relationship('Lecture', backref='teacher', lazy='dynamic')

    def set_password(self, password):
        """Hash and store password using bcrypt."""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        """Verify password against stored hash."""
        if len(password.encode('utf-8')) > 72:
            return False
        try:
            return bcrypt.check_password_hash(self.password_hash, password)
        except ValueError:
            logger.warning('Invalid password hash stored for user id=%s.', self.id)
            return False

    @property
    def is_admin(self):
        """Check if user has admin role."""
        return self.role == 'admin'

    @property
    def is_student(self):
        """Check whether this account represents a student."""
        return False

    def __repr__(self):
        return f'<User {self.email} ({self.role})>'
