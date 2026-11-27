"""WSGI entry point for production deployment (Gunicorn/uWSGI)."""
from app import create_app

app = create_app()
