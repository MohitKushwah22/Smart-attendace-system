import sqlite3
import datetime

DB_FILE = 'attendance_system.db'

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    # Schema setup is handled primarily by database_setup.py now
    pass

def get_total_students():
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]

def get_today_attendance_count():
    today = datetime.date.today().strftime("%Y-%m-%d")
    with get_db() as conn:
        return conn.execute('''
            SELECT COUNT(a.id) 
            FROM attendance a 
            JOIN lectures l ON a.lecture_id = l.id 
            WHERE l.date=?
        ''', (today,)).fetchone()[0]

def get_all_attendance(date_filter=None):
    with get_db() as conn:
        query = '''
            SELECT a.id, s.name, s.roll_number, l.date as date, a.timestamp as time, a.status, a.confidence
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            JOIN lectures l ON a.lecture_id = l.id
        '''
        if date_filter:
            query += " WHERE l.date=?"
            return conn.execute(query, (date_filter,)).fetchall()
        return conn.execute(query).fetchall()

def get_students():
    with get_db() as conn:
        return conn.execute("SELECT * FROM students").fetchall()

def delete_student_by_roll(roll_number):
    with get_db() as conn:
        student = conn.execute("SELECT id FROM students WHERE roll_number=?", (roll_number,)).fetchone()
        if student:
            student_id = student['id']
            conn.execute("DELETE FROM students WHERE id=?", (student_id,))
            conn.execute("DELETE FROM attendance WHERE student_id=?", (student_id,))

def update_student_info(roll_number, new_name, new_department):
    """
    Updates student's basic details in the records.
    """
    with get_db() as conn:
        conn.execute('''
            UPDATE students 
            SET name = ?, department = ?
            WHERE roll_number = ?
        ''', (new_name, new_department, roll_number))
        conn.commit()
        return True
