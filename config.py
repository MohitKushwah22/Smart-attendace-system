"""
Application configuration classes.
Loads settings from environment variables with sensible defaults.
"""
import os
from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


def _database_uri():
    database_url = os.environ.get('DATABASE_URL')
    if database_url:
        return database_url

    database_parts = {
        'username': os.environ.get('DB_USERNAME'),
        'password': os.environ.get('DB_PASSWORD'),
        'host': os.environ.get('DB_HOST'),
        'database': os.environ.get('DB_NAME'),
    }
    if any(database_parts.values()):
        missing_parts = [key for key, value in database_parts.items() if not value]
        if missing_parts:
            missing = ', '.join(missing_parts)
            raise RuntimeError(f'Missing database environment variables: {missing}')

        try:
            port = int(os.environ.get('DB_PORT', '5432'))
        except ValueError as exc:
            raise RuntimeError('DB_PORT must be an integer.') from exc

        return URL.create(
            drivername=os.environ.get('DB_DRIVERNAME', 'postgresql+psycopg2'),
            username=database_parts['username'],
            password=database_parts['password'],
            host=database_parts['host'],
            port=port,
            database=database_parts['database'],
        ).render_as_string(hide_password=False)

    return 'sqlite:///attendance_system.db'


class Config:
    """Base configuration shared across all environments."""
    SECRET_KEY = os.environ.get('SECRET_KEY')
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    APP_BASE_URL = os.environ.get('APP_BASE_URL')

    # Password reset email settings
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').strip().lower() in {
        '1', 'true', 'yes', 'on'
    }
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', '')
    PASSWORD_RESET_TOKEN_TTL_SECONDS = 15 * 60
    PASSWORD_RESET_RATE_IP_LIMIT = 5
    PASSWORD_RESET_RATE_EMAIL_LIMIT = 3

    # Face Recognition settings
    FACE_CONFIDENCE_THRESHOLD = float(os.environ.get('FACE_CONFIDENCE_THRESHOLD', 0.45))
    FACE_MIN_DETECTIONS = int(os.environ.get('FACE_MIN_DETECTIONS', 1))
    FACE_CAPTURE_COUNT = int(os.environ.get('FACE_CAPTURE_COUNT', 20))

    # Folder paths
    DATASET_FOLDER = os.environ.get('DATASET_FOLDER', 'dataset')
    ENCODINGS_FOLDER = os.environ.get('ENCODINGS_FOLDER', 'encodings')

    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')


class DevelopmentConfig(Config):
    """Development-specific overrides."""
    DEBUG = False  # Keep False to avoid dlib/OpenCV heap corruption with reloader
    LOG_LEVEL = 'DEBUG'
    APP_BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5000')


class ProductionConfig(Config):
    """Production-specific overrides."""
    DEBUG = False
    LOG_LEVEL = 'WARNING'
    SESSION_COOKIE_SECURE = True


class TestingConfig(Config):
    """Testing-specific overrides."""
    TESTING = True
    SECRET_KEY = 'test-only-secret-key'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    APP_BASE_URL = 'http://localhost'
    LOG_LEVEL = 'DEBUG'


# Map string names to config classes
config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
}
