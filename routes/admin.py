"""
Admin routes — manage subjects, assign teachers, build timetable.
Only accessible to admin users.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from utils.decorators import admin_required
from services.admin_service import (
    get_all_teachers, create_subject, get_all_subjects, delete_subject,
    create_timetable_slot, delete_timetable_slot, get_all_timetable_slots
)

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/')
@login_required
@admin_required
def index():
    """Admin management panel — subjects, teachers, and timetable."""
    teachers = get_all_teachers()
    subjects = get_all_subjects()
    timetable = get_all_timetable_slots()
    return render_template('admin/manage.html',
                           teachers=teachers,
                           subjects=subjects,
                           timetable=timetable)


@admin_bp.route('/subject/create', methods=['POST'])
@login_required
@admin_required
def create_subject_route():
    """Create a new subject and assign to a teacher."""
    subject_name = request.form.get('subject_name', '').strip()
    teacher_id = request.form.get('teacher_id')

    subject, error = create_subject(subject_name, teacher_id)
    if error:
        flash(error, 'error')
    else:
        flash(f'Subject "{subject_name}" created successfully!', 'success')
    return redirect(url_for('admin.index'))


@admin_bp.route('/subject/<int:subject_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_subject_route(subject_id):
    """Delete a subject and its timetable slots."""
    if delete_subject(subject_id):
        flash('Subject deleted.', 'success')
    else:
        flash('Subject not found.', 'error')
    return redirect(url_for('admin.index'))


@admin_bp.route('/teacher/<int:teacher_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_teacher_route(teacher_id):
    """Delete a teacher account."""
    from services.admin_service import delete_teacher
    if delete_teacher(teacher_id):
        flash('Teacher account permanently deleted.', 'success')
    else:
        flash('Teacher not found or cannot be deleted.', 'error')
    return redirect(url_for('admin.index'))


@admin_bp.route('/timetable/create', methods=['POST'])
@login_required
@admin_required
def create_slot_route():
    """Create a new timetable slot."""
    day = request.form.get('day')
    start_time = request.form.get('start_time')
    end_time = request.form.get('end_time')
    subject_id = request.form.get('subject_id')
    teacher_id = request.form.get('teacher_id')
    room = request.form.get('room', '').strip()

    slot, error = create_timetable_slot(day, start_time, end_time, subject_id, teacher_id, room)
    if error:
        flash(error, 'error')
    else:
        flash(f'Lecture slot added: {day} {start_time}–{end_time}', 'success')
    return redirect(url_for('admin.index'))


@admin_bp.route('/timetable/<int:slot_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_slot_route(slot_id):
    """Delete a timetable slot."""
    if delete_timetable_slot(slot_id):
        flash('Timetable slot deleted.', 'success')
    else:
        flash('Slot not found.', 'error')
    return redirect(url_for('admin.index'))
