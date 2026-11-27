"""
Student service — handles student CRUD operations.
"""
import os
import shutil
import logging
from flask import current_app
from models.student import Student
from extensions import db

logger = logging.getLogger(__name__)


def get_all_students():
    """Return all registered students."""
    return Student.query.order_by(Student.name).all()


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
