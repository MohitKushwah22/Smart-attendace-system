"""
Seed script — populates the database with sample faculty, subjects, and timetable.
Updated to work with the new SQLAlchemy ORM models.
"""
from app import create_app
from extensions import db, bcrypt
from models.user import User
from models.subject import Subject
from models.timetable import TimetableSlot


def seed_timetable():
    app = create_app()
    with app.app_context():
        print("Clearing old timetable and subject data...")
        TimetableSlot.query.delete()
        Subject.query.delete()
        db.session.commit()

        print("Seeding Faculty Profiles...")
        faculties = [
            ('Prof. Rupali Jain', 'rup@acropolis.in', 'password123', 'RUP'),
            ('Prof. Kavita Namdeo', 'kn@acropolis.in', 'password123', 'KN'),
            ('Prof. Rashi Choudhary', 'rc@acropolis.in', 'password123', 'RC'),
            ('Prof. Aquib Multani', 'aq@acropolis.in', 'password123', 'AQ'),
            ('Prof. Anurag Punde', 'ap@acropolis.in', 'password123', 'AP'),
            ('Prof. SK / NPS', 'minor@acropolis.in', 'password123', 'SK'),
            ('CDC Trainer', 'cdc@acropolis.in', 'password123', 'CDC'),
        ]

        t_map = {}
        for name, email, pwd, code in faculties:
            user = User.query.filter_by(email=email).first()
            if not user:
                user = User(name=name, email=email, role='teacher')
                user.set_password(pwd)
                db.session.add(user)
                db.session.flush()
            t_map[code] = user.id

        print("Seeding Subjects...")
        subjects_data = [
            ('CS 601: Machine Learning', t_map['RUP'], 'ML'),
            ('CS 602: Computer Networks', t_map['KN'], 'CN'),
            ('CS 603(B): Computer Graphics', t_map['RC'], 'CG'),
            ('CS 604(B): Project Management', t_map['AQ'], 'PM'),
            ('CS 605: Data Analytics Lab', t_map['AP'], 'DA'),
            ('CS 606: Skill Development Lab', t_map['AQ'], 'SD'),
            ('CS 608: Minor Project-II', t_map['SK'], 'MP'),
            ('CDC Training', t_map['CDC'], 'CDC'),
        ]

        s_map = {}
        for sname, tid, code in subjects_data:
            subj = Subject(subject_name=sname, teacher_id=tid)
            db.session.add(subj)
            db.session.flush()
            s_map[code] = subj.id

        print("Seeding Timetable...")
        schedule = [
            ('Monday', '08:20', '09:05', s_map['PM'], t_map['AQ'], 'Room 119'),
            ('Monday', '09:05', '10:40', s_map['CN'], t_map['KN'], 'Room 135'),
            ('Monday', '11:20', '12:10', s_map['ML'], t_map['RUP'], 'Room 119'),
            ('Monday', '12:10', '13:00', s_map['CN'], t_map['KN'], 'Room 119'),
            ('Monday', '13:00', '14:40', s_map['MP'], t_map['SK'], 'Room 135'),
            ('Tuesday', '08:20', '09:05', s_map['PM'], t_map['AQ'], 'Room 119'),
            ('Tuesday', '09:05', '10:40', s_map['SD'], t_map['AQ'], 'Lab 17'),
            ('Tuesday', '11:20', '12:10', s_map['CG'], t_map['RC'], 'Room 119'),
            ('Tuesday', '12:10', '13:50', s_map['ML'], t_map['RUP'], 'Room 135'),
            ('Tuesday', '13:50', '14:40', s_map['CN'], t_map['KN'], 'Room 119'),
            ('Wednesday', '08:20', '10:40', s_map['CDC'], t_map['CDC'], 'Room 119'),
            ('Wednesday', '11:20', '12:10', s_map['CG'], t_map['RC'], 'Room 119'),
            ('Wednesday', '12:10', '13:00', s_map['PM'], t_map['AQ'], 'Room 119'),
            ('Wednesday', '13:00', '13:50', s_map['ML'], t_map['RUP'], 'Room 119'),
            ('Wednesday', '13:50', '14:40', s_map['CN'], t_map['KN'], 'Room 119'),
            ('Thursday', '08:20', '10:40', s_map['CDC'], t_map['CDC'], 'Room 119'),
            ('Thursday', '11:20', '12:10', s_map['CG'], t_map['RC'], 'Room 119'),
            ('Thursday', '12:10', '13:50', s_map['DA'], t_map['AP'], 'Lab 116'),
            ('Thursday', '13:50', '14:40', s_map['ML'], t_map['RUP'], 'Room 119'),
            ('Friday', '08:20', '10:40', s_map['CDC'], t_map['CDC'], 'Room 119'),
            ('Friday', '11:20', '12:10', s_map['CG'], t_map['RC'], 'Room 119'),
            ('Friday', '12:10', '13:00', s_map['CN'], t_map['KN'], 'Room 119'),
            ('Friday', '13:00', '13:50', s_map['ML'], t_map['RUP'], 'Room 119'),
            ('Friday', '13:50', '14:40', s_map['PM'], t_map['AQ'], 'Room 119'),
            ('Saturday', '11:20', '13:00', s_map['MP'], t_map['SK'], 'Room 121'),
            ('Saturday', '13:50', '14:40', s_map['MP'], t_map['SK'], 'Room 121'),
        ]

        for day, st, et, sid, tid, room in schedule:
            slot = TimetableSlot(day=day, start_time=st, end_time=et,
                                  subject_id=sid, teacher_id=tid, room=room)
            db.session.add(slot)

        db.session.commit()
        print("Timetable seeded successfully!")


if __name__ == "__main__":
    seed_timetable()