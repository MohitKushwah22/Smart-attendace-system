"""
Student management routes — CRUD operations and face training.
"""
from flask import (
    Blueprint, abort, flash, jsonify, redirect, render_template, request,
    url_for,
)
from flask_login import current_user, login_required
from extensions import db
from models.student import Student
from services.student_service import (
    create_student_with_access, delete_student, get_all_students,
    get_student_attendance_summary, get_students_for_teacher,
    get_subjects_for_student_assignment, update_student,
    update_student_access,
)
from services.face_service import capture_faces, train_all
from utils.decorators import staff_required, student_required
from utils.csrf import get_csrf_token, require_csrf_token
from utils.validators import validate_reset_password

students_bp = Blueprint('students', __name__)


def _student_access_csrf_token():
    return get_csrf_token('student_access')


@students_bp.route('/students')
@login_required
@staff_required
def list_students():
    """Display all registered students."""
    if current_user.is_admin:
        students_list = get_all_students()
        teacher_id = None
    else:
        teacher_id = current_user.id
        students_list = get_students_for_teacher(teacher_id)
    subjects = get_subjects_for_student_assignment(teacher_id)
    return render_template(
        'students/list.html',
        students=students_list,
        subjects=subjects,
    )


@students_bp.route('/students/register', methods=['GET', 'POST'])
@login_required
@staff_required
def register_student():
    """Register a new student and capture face images."""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()

        if not all([name, roll_number, department]):
            flash('All fields are required.', 'error')
            return redirect(url_for('students.register_student'))

        subject_ids = request.form.getlist('subject_ids')
        password = request.form.get('initial_password', '')
        student, error = create_student_with_access(
            name,
            roll_number,
            department,
            password,
            subject_ids,
        )
        if error:
            flash(f"Registration Failed: {error}", "error")
            return redirect(url_for('students.register_student'))

        captured = capture_faces(name, roll_number, department)
        training_message = train_all()
        if captured <= 0:
            flash(
                f'Student {name} was saved, but no face images were captured. '
                'Check camera access and try face enrollment again.',
                'error',
            )
        elif not training_message.startswith('Training completed.'):
            flash(
                f'Student {name} was saved, but face training failed: {training_message}',
                'error',
            )
        else:
            flash(
                f'Student {name} ({roll_number}) was registered and face enrollment completed.',
                'success',
            )
        return redirect(url_for('students.register_student'))

    teacher_id = None if current_user.is_admin else current_user.id
    return render_template(
        'students/register.html',
        subjects=get_subjects_for_student_assignment(teacher_id),
    )


@students_bp.route('/students/<int:student_id>/access', methods=['GET', 'POST'])
@login_required
@staff_required
def manage_student_access(student_id):
    """Assign subjects and provision or reset a student's individual account."""
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    teacher_id = None if current_user.is_admin else current_user.id
    subjects = get_subjects_for_student_assignment(teacher_id)
    if request.method == 'POST':
        require_csrf_token('student_access')
        password = request.form.get('initial_password', '')
        updated, error = update_student_access(
            student.id,
            request.form.getlist('subject_ids'),
            password=password or None,
            teacher_id=teacher_id,
        )
        if not updated:
            flash(error, 'error')
        else:
            flash('Student access and subject assignments were updated.', 'success')
            return redirect(url_for('students.list_students'))

    return render_template(
        'students/access.html',
        student=student,
        subjects=subjects,
        csrf_token=_student_access_csrf_token(),
    )


@students_bp.route('/student/dashboard')
@login_required
@student_required
def student_dashboard():
    """Show only the signed-in student's own information and attendance."""
    if current_user.must_change_password:
        return redirect(url_for('students.student_profile'))
    summary = get_student_attendance_summary(current_user.student_id)
    if summary is None:
        abort(404)
    return render_template('dashboard/student.html', summary=summary)


@students_bp.route('/student/profile', methods=['GET', 'POST'])
@login_required
@student_required
def student_profile():
    """Allow a student to change the initial or current password."""
    if request.method == 'POST':
        require_csrf_token('student_access')
        current_password = request.form.get('current_password', '')
        password = request.form.get('password', '')
        confirmation = request.form.get('confirm_password', '')

        if not current_user.check_password(current_password):
            flash('Current password is incorrect.', 'error')
        else:
            valid, error = validate_reset_password(password)
            if not valid:
                flash(error, 'error')
            elif password != confirmation:
                flash('The passwords do not match.', 'error')
            else:
                current_user.set_password(password)
                current_user.must_change_password = False
                db.session.commit()
                flash('Your password has been updated.', 'success')
                return redirect(url_for('students.student_dashboard'))

    return render_template(
        'students/profile.html',
        csrf_token=_student_access_csrf_token(),
        must_change_password=current_user.must_change_password,
    )


@students_bp.route('/students/<roll_number>/delete', methods=['POST'])
@login_required
@staff_required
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
@staff_required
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
@staff_required
def train():
    """AJAX endpoint — trigger AI face model retraining."""
    result = train_all()
    return jsonify({'message': result})
