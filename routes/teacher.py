"""Teacher self-service profile routes."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from services.admin_service import update_teacher
from utils.csrf import get_csrf_token, require_csrf_token
from utils.decorators import role_required

teacher_bp = Blueprint('teacher', __name__)


@teacher_bp.route('/teacher/profile', methods=['GET', 'POST'])
@login_required
@role_required('teacher')
def profile():
    """Allow teachers to update their name and email without changing password."""
    if request.method == 'POST':
        require_csrf_token('teacher_profile')
        updated, error = update_teacher(
            current_user.id,
            request.form.get('name', ''),
            request.form.get('email', ''),
        )
        if not updated:
            flash(error, 'error')
        else:
            flash('Teacher profile updated successfully.', 'success')
            return redirect(url_for('teacher.profile'))

    return render_template(
        'teacher/profile.html',
        csrf_token=get_csrf_token('teacher_profile'),
    )
