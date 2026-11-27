"""
Lecture model — represents a specific lecture instance on a given date.
"""
from extensions import db


class Lecture(db.Model):
    """A concrete lecture session instance for a specific date."""
    __tablename__ = 'lectures'

    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    date = db.Column(db.String(20), nullable=False)  # 'YYYY-MM-DD'
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)

    # Relationships
    attendance_records = db.relationship('Attendance', backref='lecture', lazy='dynamic',
                                         cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Lecture {self.date} {self.start_time}-{self.end_time}>'
