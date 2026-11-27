"""
Timetable service — handles timetable queries, lecture detection, and scheduling.
"""
import logging
from datetime import datetime
from models.timetable import TimetableSlot
from models.lecture import Lecture
from models.subject import Subject
from extensions import db

logger = logging.getLogger(__name__)


def get_current_lecture(teacher_id=None):
    """
    Auto-detect the currently running lecture based on day and time.
    Returns dict with lecture info or None.
    """
    now = datetime.now()
    current_day = now.strftime('%A')
    current_time = now.strftime('%H:%M')

    query = db.session.query(
        TimetableSlot.id.label('timetable_id'),
        TimetableSlot.subject_id,
        TimetableSlot.teacher_id,
        TimetableSlot.room,
        Subject.subject_name,
        TimetableSlot.start_time,
        TimetableSlot.end_time
    ).join(Subject, TimetableSlot.subject_id == Subject.id
    ).filter(
        TimetableSlot.day == current_day,
        TimetableSlot.start_time <= current_time,
        TimetableSlot.end_time >= current_time
    )

    if teacher_id:
        query = query.filter(TimetableSlot.teacher_id == teacher_id)

    result = query.first()
    if result:
        return dict(result._mapping)
    return None


def get_teacher_timetable(teacher_id):
    """Get full weekly timetable for a specific teacher."""
    day_order = {
        'Monday': 1, 'Tuesday': 2, 'Wednesday': 3,
        'Thursday': 4, 'Friday': 5, 'Saturday': 6, 'Sunday': 7
    }

    results = db.session.query(
        TimetableSlot.id.label('timetable_id'),
        TimetableSlot.day,
        TimetableSlot.start_time,
        TimetableSlot.end_time,
        TimetableSlot.room,
        Subject.subject_name
    ).join(Subject, TimetableSlot.subject_id == Subject.id
    ).filter(TimetableSlot.teacher_id == teacher_id).all()

    # Sort by day order then start time
    sorted_results = sorted(
        [dict(r._mapping) for r in results],
        key=lambda x: (day_order.get(x['day'], 8), x['start_time'])
    )
    return sorted_results


def get_todays_lectures(teacher_id):
    """Get all lectures for the current day for a specific teacher."""
    current_day = datetime.now().strftime('%A')

    results = db.session.query(
        TimetableSlot.id.label('timetable_id'),
        TimetableSlot.start_time,
        TimetableSlot.end_time,
        TimetableSlot.room,
        Subject.subject_name
    ).join(Subject, TimetableSlot.subject_id == Subject.id
    ).filter(
        TimetableSlot.day == current_day,
        TimetableSlot.teacher_id == teacher_id
    ).order_by(TimetableSlot.start_time).all()

    return [dict(r._mapping) for r in results]


def get_lecture_stats(teacher_id):
    """Calculate stats: total lectures today, completed, and pending."""
    todays = get_todays_lectures(teacher_id)
    total = len(todays)
    current_time = datetime.now().strftime('%H:%M')
    completed = sum(1 for l in todays if l['end_time'] < current_time)
    pending = total - completed

    return {
        'total': total,
        'completed': completed,
        'pending': pending,
        'current_time_raw': current_time
    }


def register_lecture_session(teacher_id):
    """
    Check if a class is running now. If so, create/find a Lecture session
    for today and return its ID for attendance tracking.
    If no timetable match, create an ad-hoc lecture session so the teacher
    can still take attendance manually.
    """
    today_date = datetime.now().strftime('%Y-%m-%d')
    current_time = datetime.now().strftime('%H:%M')

    current_class = get_current_lecture(teacher_id)

    if current_class:
        # Check if session already exists for today's slot
        existing = Lecture.query.filter_by(
            subject_id=current_class['subject_id'],
            teacher_id=teacher_id,
            date=today_date,
            start_time=current_class['start_time']
        ).first()

        if existing:
            return existing.id

        # Create new lecture session for the timetable slot
        lecture = Lecture(
            subject_id=current_class['subject_id'],
            teacher_id=teacher_id,
            date=today_date,
            start_time=current_class['start_time'],
            end_time=current_class['end_time']
        )
        db.session.add(lecture)
        db.session.commit()
        logger.info(f'Created lecture session: {lecture.id} for teacher {teacher_id}')
        return lecture.id

    # No timetable match — return None so that attendance can only be taken during scheduled hours
    return None


def update_lecture_time(timetable_id, teacher_id, new_start, new_end, new_day=None):
    """Update a timetable slot's schedule (day/time swap)."""
    slot = TimetableSlot.query.filter_by(
        id=timetable_id,
        teacher_id=teacher_id
    ).first()

    if not slot:
        return False

    slot.start_time = new_start
    slot.end_time = new_end
    if new_day:
        slot.day = new_day

    try:
        db.session.commit()
        logger.info(f'Timetable slot {timetable_id} updated.')
        return True
    except Exception as e:
        db.session.rollback()
        logger.error(f'Error updating timetable: {e}')
        return False


def get_teacher_subjects(teacher_id):
    """Get list of subject names assigned to a teacher."""
    subjects = Subject.query.filter_by(teacher_id=teacher_id).all()
    if subjects:
        return [s.subject_name for s in subjects]
    return ["No Subjects Assigned"]
