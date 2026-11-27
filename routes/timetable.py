"""
Timetable routes — view and edit weekly schedule.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from services.timetable_service import get_teacher_timetable, update_lecture_time

timetable_bp = Blueprint('timetable', __name__)


@timetable_bp.route('/timetable')
@login_required
def view():
    """Display teacher's weekly timetable."""
    schedule = get_teacher_timetable(current_user.id)
    return render_template('timetable/view.html', schedule=schedule)


@timetable_bp.route('/timetable/update', methods=['POST'])
@login_required
def update():
    """Update/reschedule a timetable slot."""
    timetable_id = request.form.get('timetable_id')
    new_start_time = request.form.get('new_start_time')
    new_end_time = request.form.get('new_end_time')
    new_day = request.form.get('new_day')

    success = update_lecture_time(timetable_id, current_user.id,
                                  new_start_time, new_end_time, new_day)
    if success:
        flash("Timetable updated successfully", "success")
    else:
        flash("Failed to update timetable", "error")

    return redirect(url_for('timetable.view'))
