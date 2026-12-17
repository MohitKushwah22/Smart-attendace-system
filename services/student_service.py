"""
Student service — handles student CRUD operations.
"""
import os
import shutil
import logging
from flask import current_app
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from models.attendance import Attendance
from models.lecture import Lecture
from models.student import Student
from models.student_account import StudentAccount
from models.subject import Subject
from extensions import db
from utils.validators import validate_name, validate_password, validate_roll_number

logger = logging.getLogger(__name__)


def get_all_students():
    """Return all registered students."""
    return Student.query.order_by(Student.name).all()


def get_students_for_teacher(teacher_id):
    """Return only students enrolled in one of the teacher's subjects."""
    return Student.query.filter(
        Student.subjects.any(Subject.teacher_id == teacher_id)
    ).order_by(Student.name).all()


def get_subjects_for_student_assignment(teacher_id=None):
    """Return assignable subjects, optionally limited to one teacher."""
    query = Subject.query.order_by(Subject.subject_name)
    if teacher_id is not None:
        query = query.filter_by(teacher_id=teacher_id)
    return query.all()


def get_student_by_roll(roll_number):
    """Find student by roll number."""
    return Student.query.filter_by(roll_number=roll_number).first()


def get_student_by_id(student_id):
    """Find student by ID."""
    return Student.query.get(student_id)


def create_student(name, roll_number, department):
    """
    Create a new student record.
    Returns (student, error_message).
    """
    existing = Student.query.filter_by(roll_number=roll_number).first()
    if existing:
        return None, f"Roll Number '{roll_number}' is already registered."

    folder = os.path.join(current_app.config['DATASET_FOLDER'],
                          f"{name}_{roll_number}")

    student = Student(
        name=name,
        roll_number=roll_number,
        department=department,
        image_folder=folder
    )
    try:
        db.session.add(student)
        db.session.commit()
        logger.info(f'Student created: {roll_number} - {name}')
        return student, None
    except Exception as e:
        db.session.rollback()
        logger.error(f'Error creating student: {e}')
        return None, f"Roll Number '{roll_number}' is already registered or another database error occurred."


def create_student_with_access(name, roll_number, department, password, subject_ids):
    """Create a student, individual login, and validated subject enrollments."""
    name = (name or '').strip()
    roll_number = (roll_number or '').strip()
    department = (department or '').strip()

    for validator, value in (
        (validate_name, name),
        (validate_roll_number, roll_number),
        (validate_password, password),
    ):
        valid, error = validator(value)
        if not valid:
            return None, error
    if not department:
        return None, 'Department is required.'

    if Student.query.filter(
        func.lower(Student.roll_number) == roll_number.casefold()
    ).first():
        return None, f"Roll Number '{roll_number}' is already registered."

    try:
        requested_subject_ids = {int(subject_id) for subject_id in subject_ids}
    except (TypeError, ValueError):
        return None, 'One or more selected subjects are invalid.'

    subjects = Subject.query.filter(
        Subject.id.in_(requested_subject_ids)
    ).all() if requested_subject_ids else []
    if len(subjects) != len(requested_subject_ids):
        return None, 'One or more selected subjects are unavailable.'

    folder = os.path.join(
        current_app.config['DATASET_FOLDER'],
        f'{name}_{roll_number}',
    )
    student = Student(
        name=name,
        roll_number=roll_number,
        department=department,
        image_folder=folder,
        subjects=subjects,
    )
    account = StudentAccount(must_change_password=True)
    account.set_password(password)
    student.account = account
    db.session.add(student)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, f"Roll Number '{roll_number}' is already registered."

    logger.info('Student created with account: %s', roll_number)
    return student, None


def update_student_access(student_id, subject_ids, password=None, teacher_id=None):
    """Update a student's subject enrollments and optionally reset their password."""
    student = db.session.get(Student, student_id)
    if not student:
        return False, 'Student not found.'

    try:
        requested_subject_ids = {int(subject_id) for subject_id in subject_ids}
    except (TypeError, ValueError):
        return False, 'One or more selected subjects are invalid.'

    query = Subject.query.filter(Subject.id.in_(requested_subject_ids))
    if teacher_id is not None:
        query = query.filter_by(teacher_id=teacher_id)
    subjects = query.all() if requested_subject_ids else []
    if len(subjects) != len(requested_subject_ids):
        return False, 'One or more selected subjects are unavailable to your account.'

    account = student.account
    if password:
        valid, error = validate_password(password)
        if not valid:
            return False, error
        if account is None:
            account = StudentAccount(student=student)
            db.session.add(account)
        account.set_password(password)
        account.must_change_password = True

    student.subjects = subjects
    db.session.commit()
    return True, None


def get_student_attendance_summary(student_id):
    """Return assigned subjects, attendance history, and percentage for one student."""
    student = db.session.get(Student, student_id)
    if not student:
        return None

    subject_ids = [subject.id for subject in student.subjects]
    lectures_query = Lecture.query.filter(Lecture.subject_id.in_(subject_ids))
    total_lectures = lectures_query.count() if subject_ids else 0
    attended_lectures = Attendance.query.join(
        Lecture, Attendance.lecture_id == Lecture.id
    ).filter(
        Attendance.student_id == student_id,
        Lecture.subject_id.in_(subject_ids),
    ).count() if subject_ids else 0

    records = db.session.query(
        Attendance.id,
        Lecture.date,
        Lecture.start_time,
        Lecture.end_time,
        Attendance.timestamp,
        Attendance.status,
        Attendance.confidence,
        Subject.subject_name,
    ).join(
        Lecture, Attendance.lecture_id == Lecture.id
    ).outerjoin(
        Subject, Lecture.subject_id == Subject.id
    ).filter(
        Attendance.student_id == student_id
    ).order_by(
        Lecture.date.desc(),
        Lecture.start_time.desc(),
    ).all()

    return {
        'student': student,
        'subjects': student.subjects,
        'total_lectures': total_lectures,
        'attended_lectures': attended_lectures,
        'attendance_percentage': (
            round(attended_lectures * 100 / total_lectures, 1)
            if total_lectures else None
        ),
        'records': records,
    }


def update_student(roll_number, new_name, new_department):
    """Update student info. Returns success boolean."""
    student = Student.query.filter_by(roll_number=roll_number).first()
    if not student:
        return False
    student.name = new_name
    student.department = new_department
    db.session.commit()
    logger.info(f'Student updated: {roll_number}')
    return True


def delete_student(roll_number):
    """Delete student, their dataset folder, and attendance records."""
    student = Student.query.filter_by(roll_number=roll_number).first()
    if not student:
        return False

    # Delete dataset folder
    folder_path = os.path.join(current_app.config['DATASET_FOLDER'],
                               f"{student.name}_{student.roll_number}")
    if os.path.exists(folder_path):
        try:
            shutil.rmtree(folder_path, ignore_errors=True)
            logger.info(f'Deleted dataset folder: {folder_path}')
        except Exception as e:
            logger.warning(f'Failed to delete dataset folder: {folder_path}, error: {e}')

    # Cascade delete handles attendance records
    db.session.delete(student)
    db.session.commit()
    logger.info(f'Student deleted: {roll_number}')
    return True


def get_total_students():
    """Get total count of registered students."""
    return Student.query.count()
