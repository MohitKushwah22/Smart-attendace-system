"""
Admin service — manage subjects, teachers, and timetable assignments.
"""
import logging
from models.user import User
from models.subject import Subject
from models.timetable import TimetableSlot
from extensions import db

logger = logging.getLogger(__name__)


def get_all_teachers():
    """Return all teacher and admin users."""
    return User.query.order_by(User.name).all()


def create_subject(subject_name, teacher_id):
    """
    Create a new subject and assign it to a teacher.
    Returns (subject, error_message).
    """
    if not subject_name or not subject_name.strip():
        return None, 'Subject name is required.'

    subject = Subject(subject_name=subject_name.strip(), teacher_id=teacher_id)
    db.session.add(subject)
    db.session.commit()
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

    if start_time >= end_time:
        return None, 'Start time must be before end time.'

    slot = TimetableSlot(
        day=day,
        start_time=start_time,
        end_time=end_time,
        subject_id=int(subject_id),
        teacher_id=int(teacher_id) if teacher_id else None,
        room=room or ''
    )
    db.session.add(slot)
    db.session.commit()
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
