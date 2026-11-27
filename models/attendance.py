"""
Attendance model — records a student's presence at a lecture.
"""
from extensions import db


class Attendance(db.Model):
    """Attendance record linking a student to a lecture session."""
    __tablename__ = 'attendance'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    lecture_id = db.Column(db.Integer, db.ForeignKey('lectures.id'), nullable=False)
    timestamp = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(20), default='Present')
    confidence = db.Column(db.Float)

    # Unique constraint: one student can only be marked once per lecture
    __table_args__ = (
        db.UniqueConstraint('student_id', 'lecture_id', name='uq_student_lecture'),
    )

    def __repr__(self):
        return f'<Attendance student={self.student_id} lecture={self.lecture_id}>'
