"""
Attendance service — handles marking attendance and querying records.
"""
import logging
import datetime
from models.attendance import Attendance
from models.lecture import Lecture
from models.student import Student
from extensions import db

logger = logging.getLogger(__name__)


def mark_attendance(student_id, lecture_id, confidence):
    """
    Mark student as present for a lecture.
    Prevents duplicate entries per lecture (same student + same lecture).
    A student CAN be marked in multiple lectures/subjects on the same day.
    Returns (success, message).
    """
    # Check if already marked for THIS specific lecture
    existing = Attendance.query.filter_by(
        student_id=student_id,
        lecture_id=lecture_id
    ).first()

    if existing:
        return False, 'Already marked.'

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = Attendance(
        student_id=student_id,
        lecture_id=lecture_id,
        timestamp=now,
        status='Present',
        confidence=confidence
    )

    try:
        db.session.add(record)
        db.session.commit()
        logger.info(f'Attendance marked: student={student_id}, lecture={lecture_id}, conf={confidence}')
        return True, 'Marked successfully.'
    except Exception as e:
        db.session.rollback()
        logger.error(f'Error marking attendance: {e}')
        return False, str(e)


def get_attendance_records(date_filter=None, lecture_id=None, teacher_id=None, student_id=None):
    """
    Retrieve attendance records with student, lecture, and subject info.
    Returns list of dicts for template rendering.
    """
    from models.subject import Subject

    query = db.session.query(
        Attendance.id,
        Student.name,
        Student.roll_number,
        Lecture.date.label('date'),
        Lecture.start_time,
        Lecture.end_time,
        Attendance.timestamp.label('time'),
        Attendance.status,
        Attendance.confidence,
        Attendance.lecture_id,
        Subject.subject_name.label('subject')
    ).join(Student, Attendance.student_id == Student.id
    ).join(Lecture, Attendance.lecture_id == Lecture.id
    ).outerjoin(Subject, Lecture.subject_id == Subject.id)

    if date_filter:
        query = query.filter(Lecture.date == date_filter)
    if lecture_id:
        query = query.filter(Attendance.lecture_id == lecture_id)
    if teacher_id is not None:
        query = query.filter(Lecture.teacher_id == teacher_id)
    if student_id is not None:
        query = query.filter(Attendance.student_id == student_id)

    query = query.order_by(Lecture.start_time, Student.name)
    results = query.all()
    return [dict(r._mapping) for r in results]


def get_today_attendance_count(teacher_id=None, student_id=None):
    """Count how many attendance records exist for today."""
    today = datetime.date.today().strftime("%Y-%m-%d")
    query = db.session.query(Attendance).join(
        Lecture, Attendance.lecture_id == Lecture.id
    ).filter(Lecture.date == today)
    if teacher_id is not None:
        query = query.filter(Lecture.teacher_id == teacher_id)
    if student_id is not None:
        query = query.filter(Attendance.student_id == student_id)
    return query.count()
