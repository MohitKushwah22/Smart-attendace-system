"""
Student model — represents registered students in the system.
"""
from extensions import db


class Student(db.Model):
    """Student whose face is enrolled for attendance recognition."""
    __tablename__ = 'students'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    roll_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    department = db.Column(db.String(120), nullable=False)
    image_folder = db.Column(db.String(256))

    # Relationships
    attendance_records = db.relationship('Attendance', backref='student', lazy='dynamic',
                                         cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Student {self.roll_number}: {self.name}>'
