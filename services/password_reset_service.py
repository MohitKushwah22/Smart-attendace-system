"""Password reset token lifecycle and request throttling."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import delete, func, update

from extensions import db
from models.password_reset import PasswordResetAttempt, PasswordResetToken
from models.user import User


def _token_digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _rate_limit_key(kind, value):
    secret = current_app.config['SECRET_KEY'].encode('utf-8')
    message = f'{kind}:{value}'.encode('utf-8')
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def issue_reset_token(email, role, remote_addr):
    """Return a one-time token for an eligible account, or None if ineligible/limited."""
    if role not in ('admin', 'teacher'):
        return None, False

    now = datetime.utcnow()
    hour_ago = now - timedelta(hours=1)
    ip_key = _rate_limit_key('ip', remote_addr or 'unknown')
    email_key = _rate_limit_key('email', email.strip().casefold())

    db.session.execute(delete(PasswordResetAttempt).where(
        PasswordResetAttempt.created_at < now - timedelta(days=1)
    ))
    ip_requests = PasswordResetAttempt.query.filter(
        PasswordResetAttempt.ip_key == ip_key,
        PasswordResetAttempt.created_at >= hour_ago,
    ).count()
    email_requests = PasswordResetAttempt.query.filter(
        PasswordResetAttempt.email_key == email_key,
        PasswordResetAttempt.created_at >= hour_ago,
    ).count()

    if (
        ip_requests >= current_app.config['PASSWORD_RESET_RATE_IP_LIMIT']
        or email_requests >= current_app.config['PASSWORD_RESET_RATE_EMAIL_LIMIT']
    ):
        db.session.commit()
        return None, True

    db.session.add(PasswordResetAttempt(ip_key=ip_key, email_key=email_key))
    user = User.query.filter(
        func.lower(User.email) == email.strip().lower(),
        User.role == role,
    ).first()
    if not user:
        db.session.commit()
        return None, False

    token = secrets.token_urlsafe(32)
    db.session.execute(delete(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id
    ))
    db.session.add(PasswordResetToken(
        user_id=user.id,
        role=role,
        token_hash=_token_digest(token),
        expires_at=now + timedelta(
            seconds=current_app.config['PASSWORD_RESET_TOKEN_TTL_SECONDS']
        ),
    ))
    db.session.commit()
    return token, False


def is_reset_token_valid(token, role):
    if role not in ('admin', 'teacher'):
        return False
    reset_record = PasswordResetToken.query.filter_by(
        token_hash=_token_digest(token),
        role=role,
        used_at=None,
    ).first()
    if not reset_record or reset_record.expires_at <= datetime.utcnow():
        return False
    user = db.session.get(User, reset_record.user_id)
    return bool(user and user.role == role)


def reset_password(token, role, new_password):
    """Atomically consume a valid role-bound token and update the user's hash."""
    if role not in ('admin', 'teacher'):
        return False

    now = datetime.utcnow()
    token_hash = _token_digest(token)
    reset_record = PasswordResetToken.query.filter_by(
        token_hash=token_hash,
        role=role,
        used_at=None,
    ).first()
    if not reset_record or reset_record.expires_at <= now:
        return False

    user = db.session.get(User, reset_record.user_id)
    if not user or user.role != role:
        return False

    consumed = db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == reset_record.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
            PasswordResetToken.role == role,
        )
        .values(used_at=now)
    )
    if consumed.rowcount != 1:
        db.session.rollback()
        return False

    user.set_password(new_password)
    db.session.execute(delete(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.id != reset_record.id,
    ))
    db.session.commit()
    return True


def discard_reset_token(token):
    """Remove a token when delivery fails, so an unsent link remains unusable."""
    db.session.execute(delete(PasswordResetToken).where(
        PasswordResetToken.token_hash == _token_digest(token)
    ))
    db.session.commit()
