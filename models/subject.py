"""
Subject model — represents a course/subject taught by a teacher.
"""
from extensions import db
from models.enrollment import student_subjects


class Subject(db.Model):
    """Academic subject linked to a teacher."""
    __tablename__ = 'subjects'

    id = db.Column(db.Integer, primary_key=True)
    subject_name = db.Column(db.String(200), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Relationships
    timetable_slots = db.relationship('TimetableSlot', backref='subject', lazy='dynamic')
    lectures = db.relationship('Lecture', backref='subject', lazy='dynamic')
    students = db.relationship(
        'Student',
        secondary=student_subjects,
        back_populates='subjects',
        lazy='select',
    )

    def __repr__(self):
        return f'<Subject {self.subject_name}>'
