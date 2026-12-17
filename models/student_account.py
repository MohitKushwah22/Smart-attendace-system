"""Login credentials for student records."""
import logging

from flask_login import UserMixin

from extensions import bcrypt, db

logger = logging.getLogger(__name__)


class StudentAccount(UserMixin, db.Model):
    __tablename__ = 'student_accounts'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey('students.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,
        index=True,
    )
    password_hash = db.Column(db.String(256), nullable=False)
    must_change_password = db.Column(db.Boolean, nullable=False, default=True)

    student = db.relationship('Student', back_populates='account')

    @property
    def role(self):
        return 'student'

    @property
    def is_admin(self):
        return False

    @property
    def is_student(self):
        return True

    @property
    def name(self):
        return self.student.name

    @property
    def email(self):
        return self.student.roll_number

    def get_id(self):
        return f'student:{self.id}'

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        if len(password.encode('utf-8')) > 72:
            return False
        try:
            return bcrypt.check_password_hash(self.password_hash, password)
        except ValueError:
            logger.warning('Invalid student password hash stored for account id=%s.', self.id)
            return False
