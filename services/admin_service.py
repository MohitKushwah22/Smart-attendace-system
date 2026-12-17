"""
Admin service — manage subjects, teachers, and timetable assignments.
"""
import logging
from datetime import datetime
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from models.lecture import Lecture
from models.user import User
from models.subject import Subject
from models.timetable import TimetableSlot
from extensions import db
from utils.validators import validate_email, validate_name, validate_password

logger = logging.getLogger(__name__)


def get_all_teachers():
    """Return teacher accounts only."""
    return User.query.filter_by(role='teacher').order_by(User.name).all()


def create_teacher(name, email, password):
    """Create a teacher account without changing the existing admin account."""
    name = (name or '').strip()
    email = (email or '').strip()
    for validator, value in (
        (validate_name, name),
        (validate_email, email),
        (validate_password, password),
    ):
        valid, error = validator(value)
        if not valid:
            return None, error

    existing = User.query.filter(func.lower(User.email) == email.casefold()).first()
    if existing:
        return None, 'Email already registered.'

    teacher = User(name=name, email=email, role='teacher')
    teacher.set_password(password)
    db.session.add(teacher)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, 'Email already registered.'
    logger.info('Teacher created: id=%s', teacher.id)
    return teacher, None


def update_teacher(teacher_id, name, email):
    """Update a teacher's profile while preserving the account password."""
    name = (name or '').strip()
    email = (email or '').strip()
    valid, error = validate_name(name)
    if not valid:
        return False, error
    valid, error = validate_email(email)
    if not valid:
        return False, error

    teacher = db.session.get(User, teacher_id)
    if not teacher or teacher.role != 'teacher':
        return False, 'Teacher account not found.'
    duplicate = User.query.filter(
        func.lower(User.email) == email.casefold(),
        User.id != teacher.id,
    ).first()
    if duplicate:
        return False, 'Email already registered.'

    teacher.name = name
    teacher.email = email
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False, 'Email already registered.'
    return True, None


def create_subject(subject_name, teacher_id):
    """
    Create a new subject and assign it to a teacher.
    Returns (subject, error_message).
    """
    if not subject_name or not subject_name.strip():
        return None, 'Subject name is required.'

    try:
        teacher_id = int(teacher_id)
    except (TypeError, ValueError):
        return None, 'Select a valid teacher.'
    teacher = db.session.get(User, teacher_id)
    if not teacher or teacher.role != 'teacher':
        return None, 'Select a valid teacher.'

    subject = Subject(subject_name=subject_name.strip(), teacher_id=teacher_id)
    db.session.add(subject)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, 'Could not save the subject.'
    logger.info(f'Subject created: {subject_name} → teacher_id={teacher_id}')
    return subject, None


def get_all_subjects():
    """Return all subjects with teacher info."""
    return db.session.query(
        Subject.id,
        Subject.subject_name,
        Subject.teacher_id,
        User.name.label('teacher_name')
    ).outerjoin(User, Subject.teacher_id == User.id
    ).order_by(Subject.subject_name).all()


def delete_teacher(teacher_id):
    """Delete a teacher account and nullify their subject/timetable assignments."""
    user = User.query.get(teacher_id)
    if not user or user.role != 'teacher':
        return False
    
    # Nullify references to avoid constraint errors and preserve data
    Subject.query.filter_by(teacher_id=teacher_id).update({'teacher_id': None})
    TimetableSlot.query.filter_by(teacher_id=teacher_id).update({'teacher_id': None})
    Lecture.query.filter_by(teacher_id=teacher_id).update({'teacher_id': None})
    
    db.session.delete(user)
    db.session.commit()
    logger.info(f'Teacher deleted: id={teacher_id}')
    return True


def delete_subject(subject_id):
    """Delete a subject and its timetable slots."""
    subject = Subject.query.get(subject_id)
    if not subject:
        return False
    # Delete associated timetable slots first
    TimetableSlot.query.filter_by(subject_id=subject_id).delete()
    Lecture.query.filter_by(subject_id=subject_id).update({'subject_id': None})
    db.session.delete(subject)
    db.session.commit()
    logger.info(f'Subject deleted: id={subject_id}')
    return True


def create_timetable_slot(day, start_time, end_time, subject_id, teacher_id, room):
    """
    Create a new timetable slot.
    Returns (slot, error_message).
    """
    if not all([day, start_time, end_time, subject_id]):
        return None, 'Day, time, and subject are required.'

    if day not in {
        'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'
    }:
        return None, 'Select a valid day.'

    try:
        start = datetime.strptime(start_time, '%H:%M').time()
        end = datetime.strptime(end_time, '%H:%M').time()
        subject_id = int(subject_id)
        teacher_id = int(teacher_id) if teacher_id else None
    except (TypeError, ValueError):
        return None, 'Enter a valid subject and time.'

    if start >= end:
        return None, 'Start time must be before end time.'
    subject = db.session.get(Subject, subject_id)
    if not subject:
        return None, 'Select a valid subject.'
    if teacher_id is not None:
        teacher = db.session.get(User, teacher_id)
        if not teacher or teacher.role != 'teacher':
            return None, 'Select a valid teacher.'
    else:
        teacher_id = subject.teacher_id

    slot = TimetableSlot(
        day=day,
        start_time=start_time,
        end_time=end_time,
        subject_id=int(subject_id),
        teacher_id=int(teacher_id) if teacher_id else None,
        room=room or ''
    )
    db.session.add(slot)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, 'Could not save the timetable slot.'
    logger.info(f'Timetable slot created: {day} {start_time}-{end_time}')
    return slot, None


def delete_timetable_slot(slot_id):
    """Delete a timetable slot."""
    slot = TimetableSlot.query.get(slot_id)
    if not slot:
        return False
    db.session.delete(slot)
    db.session.commit()
    logger.info(f'Timetable slot deleted: id={slot_id}')
    return True


def get_all_timetable_slots():
    """Return all timetable slots with subject and teacher info."""
    day_order = {
        'Monday': 1, 'Tuesday': 2, 'Wednesday': 3,
        'Thursday': 4, 'Friday': 5, 'Saturday': 6, 'Sunday': 7
    }

    results = db.session.query(
        TimetableSlot.id,
        TimetableSlot.day,
        TimetableSlot.start_time,
        TimetableSlot.end_time,
        TimetableSlot.room,
        TimetableSlot.subject_id,
        TimetableSlot.teacher_id,
        Subject.subject_name,
        User.name.label('teacher_name')
    ).outerjoin(Subject, TimetableSlot.subject_id == Subject.id
    ).outerjoin(User, TimetableSlot.teacher_id == User.id
    ).all()

    sorted_results = sorted(
        [dict(r._mapping) for r in results],
        key=lambda x: (day_order.get(x['day'], 8), x['start_time'])
    )
    return sorted_results
