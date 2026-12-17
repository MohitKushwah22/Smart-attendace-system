"""Database records for one-time password reset tokens and request throttling."""
from datetime import datetime

from extensions import db


class PasswordResetToken(db.Model):
    __tablename__ = 'password_reset_tokens'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(20), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)


class PasswordResetAttempt(db.Model):
    __tablename__ = 'password_reset_attempts'
    __table_args__ = (
        db.Index('ix_password_reset_attempts_ip_time', 'ip_key', 'created_at'),
        db.Index('ix_password_reset_attempts_email_time', 'email_key', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    ip_key = db.Column(db.String(64), nullable=False)
    email_key = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
