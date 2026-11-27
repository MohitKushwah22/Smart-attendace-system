"""
TimetableSlot model — represents a recurring weekly lecture slot.
"""
from extensions import db


class TimetableSlot(db.Model):
    """A recurring weekly lecture slot in the timetable."""
    __tablename__ = 'timetable'

    id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.String(20), nullable=False)  # 'Monday', 'Tuesday', etc.
    start_time = db.Column(db.String(10), nullable=False)  # 'HH:MM' format
    end_time = db.Column(db.String(10), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    room = db.Column(db.String(50))

    def __repr__(self):
        return f'<TimetableSlot {self.day} {self.start_time}-{self.end_time}>'
