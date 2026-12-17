"""
Auth routes — login, register, logout.
"""
import hmac
import logging
import secrets
import smtplib

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request, session,
    url_for,
)
from flask_login import login_user, logout_user, login_required, current_user
from services.auth_service import authenticate_student, authenticate_user, register_user
from services.email_service import send_password_reset_email
from services.password_reset_service import (
    discard_reset_token,
    is_reset_token_valid,
    issue_reset_token,
    reset_password as apply_password_reset,
)
from utils.validators import (
    validate_email, validate_name, validate_password, validate_reset_password,
)

auth_bp = Blueprint('auth', __name__)
logger = logging.getLogger(__name__)


@auth_bp.after_request
def set_password_reset_response_headers(response):
    if request.endpoint == 'auth.reset_password':
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
    return response


RESET_CONFIRMATION = (
    'If an eligible account exists for that email, password reset instructions '
    'will be sent shortly.'
)


def _password_reset_csrf_token():
    token = session.get('_password_reset_csrf')
    if not token:
        token = secrets.token_urlsafe(32)
        session['_password_reset_csrf'] = token
    return token


def _valid_password_reset_csrf():
    expected = session.get('_password_reset_csrf', '')
    submitted = request.form.get('csrf_token', '')
    return bool(expected and submitted and hmac.compare_digest(expected, submitted))


def _forgot_password_page(role):
    template = 'auth/forgot_password.html'
    if request.method == 'POST':
        if not _valid_password_reset_csrf():
            flash('This request could not be verified. Reload the page and try again.', 'error')
            return render_template(
                template, role=role, csrf_token=_password_reset_csrf_token()
            ), 400

        email = request.form.get('email', '').strip()
        valid, error = validate_email(email)
        if not valid:
            flash(error, 'error')
            return render_template(
                template, role=role, csrf_token=_password_reset_csrf_token()
            ), 400

        token, rate_limited = issue_reset_token(
            email,
            role,
            request.remote_addr,
        )
        if rate_limited:
            flash('Please wait before requesting another reset link.', 'error')
            return render_template(
                template, role=role, csrf_token=_password_reset_csrf_token()
            ), 429

        if token:
            try:
                path = url_for('auth.reset_password', role=role, token=token)
                base_url = current_app.config.get('APP_BASE_URL')
                if not base_url:
                    raise RuntimeError('APP_BASE_URL must be configured for reset emails.')
                send_password_reset_email(
                    current_app,
                    email,
                    f'{base_url.rstrip("/")}{path}',
                    role,
                )
            except (OSError, RuntimeError, smtplib.SMTPException) as error:
                discard_reset_token(token)
                logger.warning(
                    'Password reset email delivery failed (%s).',
                    type(error).__name__,
                )

        flash(RESET_CONFIRMATION, 'success')

    return render_template(
        template, role=role, csrf_token=_password_reset_csrf_token()
    )


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Request a reset link for an eligible teacher account."""
    return _forgot_password_page('teacher')


@auth_bp.route('/admin/forgot-password', methods=['GET', 'POST'])
def admin_forgot_password():
    """Request a reset link for an eligible admin account."""
    return _forgot_password_page('admin')


@auth_bp.route('/student-login', methods=['GET', 'POST'])
def student_login():
    """Authenticate students using their roll number and password."""
    if current_user.is_authenticated:
        return redirect(
            url_for('students.student_dashboard')
            if getattr(current_user, 'is_student', False)
            else url_for('dashboard.index')
        )

    if request.method == 'POST':
        roll_number = request.form.get('roll_number', '').strip()
        password = request.form.get('password', '')
        if not roll_number or not password:
            flash('Roll number and password are required.', 'error')
            return render_template('auth/student_login.html')

        account, error = authenticate_student(roll_number, password)
        if account:
            login_user(account)
            if account.must_change_password:
                return redirect(url_for('students.student_profile'))
            return redirect(url_for('students.student_dashboard'))
        flash(error, 'error')

    return render_template('auth/student_login.html')


@auth_bp.route('/reset-password/<any(admin,teacher):role>/<token>', methods=['GET', 'POST'])
def reset_password(role, token):
    """Reset a role-bound account password with a one-time email token."""
    login_endpoint = 'auth.admin_login' if role == 'admin' else 'auth.login'
    forgot_endpoint = 'auth.admin_forgot_password' if role == 'admin' else 'auth.forgot_password'

    if not is_reset_token_valid(token, role):
        flash('This reset link is invalid or expired. Request a new one.', 'error')
        return redirect(url_for(forgot_endpoint))

    if request.method == 'POST':
        if not _valid_password_reset_csrf():
            flash('This request could not be verified. Reload the page and try again.', 'error')
            return render_template(
                'auth/reset_password.html',
                role=role,
                csrf_token=_password_reset_csrf_token(),
            ), 400

        password = request.form.get('password', '')
        confirmation = request.form.get('confirm_password', '')
        valid, error = validate_reset_password(password)
        if not valid:
            flash(error, 'error')
            return render_template(
                'auth/reset_password.html',
                role=role,
                csrf_token=_password_reset_csrf_token(),
            ), 400
        if password != confirmation:
            flash('The passwords do not match.', 'error')
            return render_template(
                'auth/reset_password.html',
                role=role,
                csrf_token=_password_reset_csrf_token(),
            ), 400

        if not apply_password_reset(token, role, password):
            flash('This reset link is invalid or expired. Request a new one.', 'error')
            return redirect(url_for(forgot_endpoint))

        session.pop('_password_reset_csrf', None)
        flash('Your password has been updated. Sign in with your new password.', 'success')
        return redirect(url_for(login_endpoint))

    return render_template(
        'auth/reset_password.html',
        role=role,
        csrf_token=_password_reset_csrf_token(),
    )


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Teacher login page."""
    # Redirect if already logged in
    if current_user.is_authenticated:
        return redirect(
            url_for('students.student_dashboard')
            if getattr(current_user, 'is_student', False)
            else url_for('dashboard.index')
        )

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        # Validate inputs
        valid, err = validate_email(email)
        if not valid:
            flash(err, 'error')
            return render_template('auth/login.html')

        # Authenticate
        user, error = authenticate_user(email, password)
        if user:
            # Block admin accounts from using teacher login
            if user.is_admin:
                flash('Admin accounts must use the Admin Login.', 'error')
                return render_template('auth/login.html')
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard.index'))
        else:
            flash(error, 'error')

    return render_template('auth/login.html')


@auth_bp.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    """Admin-only login page."""
    if current_user.is_authenticated:
        return redirect(
            url_for('students.student_dashboard')
            if getattr(current_user, 'is_student', False)
            else url_for('dashboard.index')
        )

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        valid, err = validate_email(email)
        if not valid:
            flash(err, 'error')
            return render_template('auth/admin_login.html')

        user, error = authenticate_user(email, password)
        if user:
            if not user.is_admin:
                flash('Only admin accounts can login here.', 'error')
                return render_template('auth/admin_login.html')
            login_user(user)
            return redirect(url_for('dashboard.index'))
        else:
            flash(error, 'error')

    return render_template('auth/admin_login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Teacher registration page."""
    if current_user.is_authenticated:
        return redirect(
            url_for('students.student_dashboard')
            if getattr(current_user, 'is_student', False)
            else url_for('dashboard.index')
        )

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        # Validate all inputs
        for validator, value in [(validate_name, name), (validate_email, email), (validate_password, password)]:
            valid, err = validator(value)
            if not valid:
                flash(err, 'error')
                return render_template('auth/register.html')

        # Register
        user, error = register_user(name, email, password)
        if user:
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash(error, 'error')

    return render_template('auth/register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    """Log out current user."""
    if getattr(current_user, 'is_student', False):
        login_endpoint = 'auth.student_login'
    else:
        login_endpoint = 'auth.admin_login' if current_user.is_admin else 'auth.login'
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for(login_endpoint))
