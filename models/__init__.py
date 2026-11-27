"""
Database models package.
Import all models here so they are registered with SQLAlchemy.
"""
from models.user import User
from models.student import Student
from models.subject import Subject
from models.timetable import TimetableSlot
from models.lecture import Lecture
from models.attendance import Attendance

__all__ = ['User', 'Student', 'Subject', 'TimetableSlot', 'Lecture', 'Attendance']
