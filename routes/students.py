"""
Student management routes — CRUD operations and face training.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required
from services.student_service import (
    get_all_students, create_student, update_student, delete_student
)
from services.face_service import capture_faces, train_all

students_bp = Blueprint('students', __name__)


@students_bp.route('/students')
@login_required
def list_students():
    """Display all registered students."""
    students_list = get_all_students()
    return render_template('students/list.html', students=students_list)


@students_bp.route('/students/register', methods=['GET', 'POST'])
@login_required
def register_student():
    """Register a new student and capture face images."""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()

        if not all([name, roll_number, department]):
            flash('All fields are required.', 'error')
            return redirect(url_for('students.register_student'))

        student, error = create_student(name, roll_number, department)
        if error:
            flash(f"Registration Failed: {error}", "error")
            return redirect(url_for('students.register_student'))

        # Trigger face capture + retrain AI model so new student is recognized
        capture_faces(name, roll_number, department)
        train_all()  # Rebuild encodings.pickle with the new face data
        flash(f"Success: Student {name} ({roll_number}) registered successfully!", "success")
        return redirect(url_for('students.register_student'))

    return render_template('students/register.html')


@students_bp.route('/students/<roll_number>/delete', methods=['POST'])
@login_required
def delete_student_route(roll_number):
    """Delete a student and their associated data."""
    success = delete_student(roll_number)
    if success:
        # Retrain face models after deletion
        train_all()
        flash('Student deleted successfully.', 'success')
    else:
        flash('Failed to delete student.', 'error')
    return redirect(url_for('students.list_students'))


@students_bp.route('/students/update', methods=['POST'])
@login_required
def update_student_route():
    """Update student details."""
    roll_number = request.form.get('roll_number')
    new_name = request.form.get('name', '').strip()
    new_dept = request.form.get('department', '').strip()

    if update_student(roll_number, new_name, new_dept):
        flash(f"Student {roll_number} updated successfully.", "success")
    else:
        flash("Failed to update student.", "error")
    return redirect(url_for('students.list_students'))


@students_bp.route('/train')
@login_required
def train():
    """AJAX endpoint — trigger AI face model retraining."""
    result = train_all()
    return jsonify({'message': result})
