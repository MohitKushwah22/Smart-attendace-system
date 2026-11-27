"""
Live attendance routes — webcam feed and face recognition.
"""
from flask import Blueprint, render_template, Response, request
from flask_login import login_required, current_user
from services.timetable_service import register_lecture_session
from services.face_service import generate_recognition_frames

attendance_bp = Blueprint('attendance', __name__)


@attendance_bp.route('/attendance/start')
@login_required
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
def video_feed():
    """MJPEG video stream endpoint for face recognition."""
    lecture_id = request.args.get('lecture_id', type=int)
    return Response(
        generate_recognition_frames(lecture_id),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )
