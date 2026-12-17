"""
Dashboard routes — main landing page after login.
"""
from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user
from services.timetable_service import (
    get_current_lecture, get_todays_lectures, get_lecture_stats, get_teacher_subjects
)
from services.student_service import get_total_students
from services.attendance_service import get_today_attendance_count
from models.user import User

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Main dashboard view — shows teacher or admin dashboard based on role."""
    if getattr(current_user, 'is_student', False):
        return redirect(url_for('students.student_dashboard'))

    current_lecture = get_current_lecture(current_user.id)
    todays_lectures = get_todays_lectures(current_user.id)
    lecture_stats = get_lecture_stats(current_user.id)
    assigned_subjects = get_teacher_subjects(current_user.id)

    if current_user.is_admin:
        # Admin gets extra system-wide stats
        total_students = get_total_students()
        total_teachers = User.query.filter_by(role='teacher').count()
        today_count = get_today_attendance_count()

        return render_template('dashboard/admin.html',
                               current_lecture=current_lecture,
                               todays_lectures=todays_lectures,
                               lecture_stats=lecture_stats,
                               assigned_subjects=assigned_subjects,
                               total_students=total_students,
                               total_teachers=total_teachers,
                               today_attendance=today_count)

    return render_template('dashboard/teacher.html',
                           current_lecture=current_lecture,
                           todays_lectures=todays_lectures,
                           lecture_stats=lecture_stats,
                           assigned_subjects=assigned_subjects)
