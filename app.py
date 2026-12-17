"""
Smart Attendance System — App Factory
Main entry point for the Flask application.
"""
import os
import logging
from logging.handlers import RotatingFileHandler
from urllib.parse import urlsplit
import click
from flask import Flask, redirect, url_for, render_template
from sqlalchemy import func
from config import config_map
from extensions import db, login_manager, bcrypt, migrate


def create_app(config_name=None):
    """Application factory — creates and configures the Flask app."""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config_map.get(config_name, config_map['development']))
    if not app.config.get('SECRET_KEY'):
        raise RuntimeError('SECRET_KEY must be set in the environment.')
    if config_name == 'production':
        base_url = app.config.get('APP_BASE_URL') or ''
        try:
            parsed_base_url = urlsplit(base_url)
        except ValueError as exc:
            raise RuntimeError('Production APP_BASE_URL is invalid.') from exc
        if (
            parsed_base_url.scheme != 'https'
            or not parsed_base_url.netloc
            or parsed_base_url.username
            or parsed_base_url.password
            or parsed_base_url.query
            or parsed_base_url.fragment
        ):
            raise RuntimeError(
                'Production APP_BASE_URL must be an HTTPS origin without credentials or query values.'
            )
        for setting in ('MAIL_SERVER', 'MAIL_DEFAULT_SENDER'):
            if not app.config.get(setting):
                raise RuntimeError(f'{setting} must be configured in production.')
        if not app.config.get('MAIL_USE_TLS'):
            raise RuntimeError('MAIL_USE_TLS must be enabled in production.')
        if app.config.get('MAIL_USERNAME') and not app.config.get('MAIL_PASSWORD'):
            raise RuntimeError('MAIL_PASSWORD must be set when MAIL_USERNAME is configured.')

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    migrate.init_app(app, db)

    # Configure logging
    _setup_logging(app)

    # Register blueprints
    _register_blueprints(app)

    # Register error handlers
    _register_error_handlers(app)

    # User loader for Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        from models.student_account import StudentAccount
        from models.user import User
        if user_id.startswith('student:'):
            try:
                student_account_id = int(user_id.split(':', 1)[1])
            except ValueError:
                return None
            return db.session.get(StudentAccount, student_account_id)
        try:
            return db.session.get(User, int(user_id))
        except ValueError:
            return None

    # Root redirect
    @app.route('/')
    def index():
        return redirect(url_for('auth.login'))

    @app.cli.command('set-admin-credentials')
    @click.option(
        '--current-email',
        envvar='ADMIN_CURRENT_EMAIL',
        help='Current email of the admin to update when multiple admins exist.',
    )
    def set_admin_credentials(current_email=None):
        """Create or update an admin using credentials from the environment."""
        from models.user import User
        from utils.validators import validate_email, validate_name, validate_password

        email = os.environ.get('ADMIN_EMAIL', '').strip()
        password = os.environ.get('ADMIN_PASSWORD', '')
        name = os.environ.get('ADMIN_NAME', '').strip()

        valid, error = validate_email(email)
        if not valid:
            raise click.ClickException(error)

        if not password:
            password = click.prompt(
                'Admin password',
                hide_input=True,
                confirmation_prompt=True,
            )

        valid, error = validate_password(password)
        if not valid:
            raise click.ClickException(error)
        if name:
            valid, error = validate_name(name)
            if not valid:
                raise click.ClickException(error)

        admins = User.query.filter_by(role='admin').all()
        if current_email:
            admin = User.query.filter(
                func.lower(User.email) == current_email.strip().lower(),
                User.role == 'admin',
            ).first()
            if not admin:
                raise click.ClickException('No admin account matches --current-email.')
        elif len(admins) == 1:
            admin = admins[0]
        elif len(admins) > 1:
            raise click.ClickException(
                'Set ADMIN_CURRENT_EMAIL to choose which admin account to update.'
            )
        else:
            admin = None

        matching_user = User.query.filter(
            func.lower(User.email) == email.lower()
        ).first()
        if matching_user and matching_user is not admin:
            raise click.ClickException(
                'The requested email is already assigned to another account.'
            )

        if admin is None:
            admin = User(name=name or 'Administrator', email=email, role='admin')
            db.session.add(admin)
        else:
            if name:
                admin.name = name
            admin.email = email

        admin.set_password(password)
        db.session.commit()
        click.echo('Admin credentials saved.')

    # Create database tables
    with app.app_context():
        import models  # noqa: F401 — ensures all models are registered
        db.create_all()

        # Ensure required directories exist
        os.makedirs(app.config['DATASET_FOLDER'], exist_ok=True)
        os.makedirs(app.config['ENCODINGS_FOLDER'], exist_ok=True)

    app.logger.info('Smart Attendance System initialized successfully.')
    return app


def _register_blueprints(app):
    """Register all route blueprints."""
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.students import students_bp
    from routes.teacher import teacher_bp
    from routes.attendance import attendance_bp
    from routes.timetable import timetable_bp
    from routes.reports import reports_bp
    from routes.api import api_bp
    from routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(timetable_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)


def _register_error_handlers(app):
    """Register custom error pages."""
    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        app.logger.error(f'Server error: {e}')
        return render_template('errors/500.html'), 500


def _setup_logging(app):
    """Configure application logging to file and console.
    Attaches handlers to the ROOT logger so all modules
    (face_service, attendance_service, etc.) are captured.
    """
    log_level = getattr(logging, app.config.get('LOG_LEVEL', 'INFO'))

    # Create logs directory
    os.makedirs('logs', exist_ok=True)

    # File handler with rotation
    file_handler = RotatingFileHandler(
        'logs/app.log', maxBytes=1024 * 1024, backupCount=5
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
    ))

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
    ))

    # Attach to ROOT logger so ALL module loggers (face_service, etc.) are captured
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    # Avoid duplicate handlers on reload
    if not root_logger.handlers:
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)

    app.logger.addHandler(file_handler)
    app.logger.addHandler(console_handler)
    app.logger.setLevel(log_level)


# Entry point for direct execution
if __name__ == '__main__':
    # IMPORTANT: debug=False to avoid dlib/OpenCV heap corruption
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False)
