"""
REST API routes — JSON endpoints for programmatic access.
"""
import datetime
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from services.student_service import get_all_students, get_total_students
from services.attendance_service import get_attendance_records, get_today_attendance_count
from services.timetable_service import get_lecture_stats, get_current_lecture
from utils.decorators import admin_required

api_bp = Blueprint('api', __name__, url_prefix='/api')


@api_bp.route('/students')
@login_required
def students():
    """GET /api/students — list all students as JSON."""
    students_list = get_all_students()
    return jsonify({
        'status': 'success',
        'count': len(students_list),
        'data': [{
            'id': s.id,
            'name': s.name,
            'roll_number': s.roll_number,
            'department': s.department
        } for s in students_list]
    }), 200


@api_bp.route('/attendance')
@login_required
def attendance():
    """GET /api/attendance?date=YYYY-MM-DD — attendance records as JSON."""
    date_filter = request.args.get('date', datetime.date.today().strftime('%Y-%m-%d'))
    records = get_attendance_records(date_filter=date_filter)
    return jsonify({
        'status': 'success',
        'date': date_filter,
        'count': len(records),
        'data': records
    }), 200


@api_bp.route('/dashboard/stats')
@login_required
def dashboard_stats():
    """GET /api/dashboard/stats — lecture and attendance statistics."""
    stats = get_lecture_stats(current_user.id)
    current = get_current_lecture(current_user.id)
    return jsonify({
        'status': 'success',
        'lecture_stats': stats,
        'current_lecture': current,
        'total_students': get_total_students(),
        'today_attendance': get_today_attendance_count()
    }), 200


@api_bp.route('/health')
def health():
    """GET /api/health — simple health check endpoint."""
    return jsonify({'status': 'ok', 'service': 'Smart Attendance System'}), 200
