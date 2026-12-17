"""Session-bound CSRF tokens for state-changing form routes."""
import hmac
import secrets

from flask import abort, request, session


def get_csrf_token(scope):
    key = f'_csrf_{scope}'
    token = session.get(key)
    if not token:
        token = secrets.token_urlsafe(32)
        session[key] = token
    return token


def require_csrf_token(scope):
    expected = session.get(f'_csrf_{scope}', '')
    submitted = request.form.get('csrf_token', '')
    if not expected or not submitted or not hmac.compare_digest(expected, submitted):
        abort(400)
