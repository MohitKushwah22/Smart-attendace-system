"""
Application configuration classes.
Loads settings from environment variables with sensible defaults.
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Base configuration shared across all environments."""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'fallback-secret-key-change-me')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///attendance_system.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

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


class ProductionConfig(Config):
    """Production-specific overrides."""
    DEBUG = False
    LOG_LEVEL = 'WARNING'


class TestingConfig(Config):
    """Testing-specific overrides."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    LOG_LEVEL = 'DEBUG'


# Map string names to config classes
config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
}
