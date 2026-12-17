"""
Database models package.
Import all models here so they are registered with SQLAlchemy.
"""
from models.user import User
from models.student import Student
from models.student_account import StudentAccount
from models.subject import Subject
from models.timetable import TimetableSlot
from models.lecture import Lecture
from models.attendance import Attendance
from models.password_reset import PasswordResetAttempt, PasswordResetToken

__all__ = [
    'User', 'Student', 'StudentAccount', 'Subject', 'TimetableSlot', 'Lecture', 'Attendance',
    'PasswordResetAttempt', 'PasswordResetToken',
]
