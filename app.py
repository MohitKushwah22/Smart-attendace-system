"""
Smart Attendance System — App Factory
Main entry point for the Flask application.
"""
import os
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, redirect, url_for, render_template
from config import config_map
from extensions import db, login_manager, bcrypt, migrate


def create_app(config_name=None):
    """Application factory — creates and configures the Flask app."""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config_map.get(config_name, config_map['development']))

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
        from models.user import User
        return User.query.get(int(user_id))

    # Root redirect
    @app.route('/')
    def index():
        return redirect(url_for('auth.login'))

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
    from routes.attendance import attendance_bp
    from routes.timetable import timetable_bp
    from routes.reports import reports_bp
    from routes.api import api_bp
    from routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(students_bp)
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
