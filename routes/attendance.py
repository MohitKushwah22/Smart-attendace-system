"""
Live attendance routes — webcam feed and face recognition.
"""
from flask import Blueprint, jsonify, render_template, Response, request
from flask_login import login_required, current_user
from models.lecture import Lecture
from services.timetable_service import register_lecture_session
from services.face_service import generate_recognition_frames
from utils.decorators import role_required

attendance_bp = Blueprint('attendance', __name__)


@attendance_bp.route('/attendance/start')
@login_required
@role_required('teacher')
def start():
    """Live attendance page with webcam feed."""
    from flask import flash, redirect, url_for
    lecture_id = register_lecture_session(current_user.id)
    if not lecture_id:
        flash("You cannot start attendance because you have no class scheduled at this time.", "error")
        return redirect(url_for('dashboard.index'))
        
    return render_template('attendance/live.html', lecture_id=lecture_id)


@attendance_bp.route('/attendance/video_feed')
@login_required
@role_required('teacher')
def video_feed():
    """MJPEG video stream endpoint for face recognition."""
    lecture_id = request.args.get('lecture_id', type=int)
    lecture = _get_lecture(lecture_id)
    if not lecture or lecture.teacher_id != current_user.id:
        return jsonify({'status': 'error', 'message': 'Active lecture not found.'}), 404
    return Response(
        generate_recognition_frames(lecture.id, current_user.id),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={'Cache-Control': 'no-store'},
    )


def _get_lecture(lecture_id):
    if lecture_id is None:
        return None
    from extensions import db
    return db.session.get(Lecture, lecture_id)
