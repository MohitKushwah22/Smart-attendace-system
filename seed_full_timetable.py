"""
Seed script — Populates the database with the full CSE timetable from the image.
Acropolis Institute of Technology & Research, Indore
B.Tech III Year, Branch: CSE, Section: CS 5, Sem: VI, Room No. 119
Time Table: Jan-Jun 2026

Creates: Teachers, Subjects, Timetable Slots, and registers Students from dataset.
All teacher passwords: teacher123
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from app import create_app
from extensions import db, bcrypt
from models.user import User
from models.student import Student
from models.subject import Subject
from models.timetable import TimetableSlot

app = create_app()

with app.app_context():
    print("=" * 60)
    print("  SEEDING DATABASE — Full CSE Timetable")
    print("=" * 60)

    # ── Clear old timetable and subjects ──
    TimetableSlot.query.delete()
    Subject.query.delete()
    db.session.commit()
    print("[OK] Cleared old timetable and subjects.")

    # ── Password for all teachers ──
    pw_hash = bcrypt.generate_password_hash('teacher123').decode('utf-8')

    # ══════════════════════════════════════════════
    #  TEACHERS (Faculty)
    # ══════════════════════════════════════════════
    teacher_list = [
        ('Prof. Rupali Jain',      'rupali@aitr.ac.in'),
        ('Prof. Kavita Namdeo',    'kavita@aitr.ac.in'),
        ('Prof. Rashi Choudhary',  'rashi@aitr.ac.in'),
        ('Prof. Amish Srivastav',  'amish@aitr.ac.in'),
        ('Prof. Aquib Multani',    'aquib@aitr.ac.in'),
        ('Prof. Anurag Punde',     'anurag@aitr.ac.in'),
        ('Prof. Soman Kaithya',    'soman@aitr.ac.in'),
    ]

    teachers = {}  # name -> user id
    for name, email in teacher_list:
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(name=name, email=email, password_hash=pw_hash, role='teacher')
            db.session.add(user)
            db.session.flush()
            print(f"  [NEW] Teacher: {name} ({email})")
        else:
            print(f"  [EXISTS] Teacher: {name} ({email})")
        teachers[name] = user.id

    db.session.commit()

    # Short aliases for readability
    RUP = teachers['Prof. Rupali Jain']
    KN  = teachers['Prof. Kavita Namdeo']
    RC  = teachers['Prof. Rashi Choudhary']
    AS  = teachers['Prof. Amish Srivastav']
    AQ  = teachers['Prof. Aquib Multani']
    AP  = teachers['Prof. Anurag Punde']
    SK  = teachers['Prof. Soman Kaithya']

    # ══════════════════════════════════════════════
    #  SUBJECTS
    # ══════════════════════════════════════════════
    subject_list = [
        ('CS 601: Machine Learning',                      RUP),
        ('CS 602: Computer Networks',                     KN),
        ('CS 603(B): Computer Graphics & Visualization',  RC),
        ('CS 603(C): Compiler Design',                    AS),
        ('CS 604(B): Project Management',                 AQ),
        ('CS 605: Data Analytics Lab',                    AP),
        ('CS 606: Skill Development Lab',                 AQ),
        ('CS 608: Minor Project-II',                      SK),
    ]

    subjects = {}  # name -> subject id
    for sname, tid in subject_list:
        subj = Subject(subject_name=sname, teacher_id=tid)
        db.session.add(subj)
        db.session.flush()
        subjects[sname] = subj.id
        print(f"  [NEW] Subject: {sname}")

    db.session.commit()

    # Short aliases
    ML   = subjects['CS 601: Machine Learning']
    CN   = subjects['CS 602: Computer Networks']
    CGV  = subjects['CS 603(B): Computer Graphics & Visualization']
    CD   = subjects['CS 603(C): Compiler Design']
    PM   = subjects['CS 604(B): Project Management']
    DAL  = subjects['CS 605: Data Analytics Lab']
    SDL  = subjects['CS 606: Skill Development Lab']
    MP   = subjects['CS 608: Minor Project-II']

    # ══════════════════════════════════════════════
    #  TIMETABLE SLOTS
    #  Period times:
    #    I   = 08:20 – 09:05
    #    II  = 09:05 – 09:50
    #    III = 09:50 – 10:40
    #    BREAK = 10:40 – 11:20
    #    IV  = 11:20 – 12:10
    #    V   = 12:10 – 13:00
    #    VI  = 13:00 – 13:50
    #    VII = 13:50 – 14:40
    # ══════════════════════════════════════════════

    # Format: (day, start, end, subject_id, teacher_id, room)
    slots = [
        # ── MONDAY ──
        ('Monday', '08:20', '09:05', PM,  AQ, 'Room 119/118'),
        ('Monday', '09:05', '09:50', CN,  KN, 'Room 135(A)'),     # CS602(P)-B1
        ('Monday', '09:50', '10:40', ML,  RUP, 'Room 120'),       # CS601(P)-B2
        ('Monday', '11:20', '12:10', ML,  RUP, 'Room 119'),       # CS 601(L)
        ('Monday', '12:10', '13:00', CN,  KN, 'Room 119'),        # CS 602(L)
        ('Monday', '13:50', '14:40', MP,  SK, 'Room 135'),        # CS608(P)

        # ── TUESDAY ──
        ('Tuesday', '08:20', '09:05', PM,  AQ, 'Room 119/118'),
        ('Tuesday', '09:05', '10:40', SDL, AQ, 'Lab 17'),         # CS606(P) spans II-III
        ('Tuesday', '11:20', '12:10', CGV, RC, 'Room 119/118'),   # CS 603(B)/(C)(L)
        ('Tuesday', '12:10', '13:00', ML,  RUP, 'Room 135(A)'),   # CS601(P)-B1
        ('Tuesday', '13:00', '13:50', CN,  KN, 'Room 135(B)'),    # CS602(P)-B2
        ('Tuesday', '13:50', '14:40', CN,  KN, 'Room 119'),       # CS 602(L)

        # ── WEDNESDAY ──
        ('Wednesday', '11:20', '12:10', CGV, RC, 'Room 119/118'),  # CS 603(B)/(C)(L)
        ('Wednesday', '12:10', '13:00', PM,  AQ, 'Room 119/118'),  # CS 604(B)(L)
        ('Wednesday', '13:00', '13:50', ML,  RUP, 'Room 119'),     # CS 601(L)
        ('Wednesday', '13:50', '14:40', CN,  KN, 'Room 119'),      # CS 602(L)

        # ── THURSDAY ──
        ('Thursday', '11:20', '12:10', CGV, RC, 'Room 119/118'),   # CS 603(B)/(C)(L)
        ('Thursday', '12:10', '13:00', DAL, AP, 'Lab 116'),        # CS605(P)
        ('Thursday', '13:00', '13:50', ML,  RUP, 'Room 119'),      # CS 601(L)
        ('Thursday', '13:50', '14:40', ML,  RUP, 'Room 119'),      # CS 601(L)

        # ── FRIDAY ──
        ('Friday', '11:20', '12:10', CGV, RC, 'Room 119/118'),     # CS 603(B)/(C)(L)
        ('Friday', '12:10', '13:00', CN,  KN, 'Room 119'),         # CS 602(L)
        ('Friday', '13:00', '13:50', ML,  RUP, 'Room 119'),        # CS 601(L)
        ('Friday', '13:50', '14:40', PM,  AQ, 'Room 119/118'),     # CS 604(B)(L)

        # ── SATURDAY ──
        ('Saturday', '08:20', '10:40', MP, SK, 'Room 121'),        # Minor Project
        ('Saturday', '13:50', '14:40', MP, SK, 'Room 121'),        # Minor Project
    ]

    for day, start, end, sid, tid, room in slots:
        slot = TimetableSlot(
            day=day, start_time=start, end_time=end,
            subject_id=sid, teacher_id=tid, room=room
        )
        db.session.add(slot)

    db.session.commit()
    print(f"\n[OK] Created {len(slots)} timetable slots.")

    # ══════════════════════════════════════════════
    #  STUDENTS — Register from dataset folders
    # ══════════════════════════════════════════════
    dataset_dir = app.config['DATASET_FOLDER']
    registered = 0
    if os.path.exists(dataset_dir):
        for folder in os.listdir(dataset_dir):
            if '_' not in folder or not os.path.isdir(os.path.join(dataset_dir, folder)):
                continue
            name, roll = folder.rsplit('_', 1)
            name = name.strip()
            roll = roll.strip()

            existing = Student.query.filter_by(roll_number=roll).first()
            if not existing:
                student = Student(
                    name=name,
                    roll_number=roll,
                    department='Computer Science',
                    image_folder=os.path.join(dataset_dir, folder)
                )
                db.session.add(student)
                registered += 1
                print(f"  [NEW] Student: {name} ({roll})")
            else:
                print(f"  [EXISTS] Student: {existing.name} ({roll})")

        db.session.commit()

    print(f"\n[OK] {registered} new students registered.")

    # ── Summary ──
    total_users = User.query.count()
    total_subjects = Subject.query.count()
    total_slots = TimetableSlot.query.count()
    total_students = Student.query.count()

    print("\n" + "=" * 60)
    print("  SEED COMPLETE!")
    print(f"  Teachers:  {total_users}")
    print(f"  Subjects:  {total_subjects}")
    print(f"  Timetable: {total_slots} slots")
    print(f"  Students:  {total_students}")
    print("=" * 60)
    print("\n  All teacher login password: teacher123")
    print("  Teacher emails:")
    for name, email in teacher_list:
        print(f"    {name:30s} → {email}")
    print()
