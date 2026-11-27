"""
Auth routes — login, register, logout.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from services.auth_service import authenticate_user, register_user
from utils.validators import validate_email, validate_password, validate_name

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Teacher login page."""
    # Redirect if already logged in
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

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
        return redirect(url_for('dashboard.index'))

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
        return redirect(url_for('dashboard.index'))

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
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.login'))


# Setup route for first-time admin creation
@auth_bp.route('/setup_admin')
def setup_admin():
    """Create a default admin account if no users exist."""
    from models.user import User
    if User.query.count() > 0:
        return "Users already exist. Setup skipped."

    user, _ = register_user('Admin Teacher', 'admin@example.com', 'password123', role='admin')
    if user:
        return "Default admin created. Email: admin@example.com / Password: password123"
    return "Setup failed."
