"""Student-to-subject enrollment relation."""
from extensions import db


student_subjects = db.Table(
    'student_subjects',
    db.Column(
        'student_id',
        db.Integer,
        db.ForeignKey('students.id', ondelete='CASCADE'),
        primary_key=True,
    ),
    db.Column(
        'subject_id',
        db.Integer,
        db.ForeignKey('subjects.id', ondelete='CASCADE'),
        primary_key=True,
    ),
)
