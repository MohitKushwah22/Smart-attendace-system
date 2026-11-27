import sqlite3
from datetime import datetime
import os

DB_FILE = 'attendance_system.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def get_current_lecture(teacher_id=None):
    """
    Auto-detect current lecture using current_day + current_time.
    Optionally filter by teacher_id if a specific teacher's class is needed.
    """
    now = datetime.now()
    current_day = now.strftime('%A')   # e.g., 'Monday'
    current_time = now.strftime('%H:%M') # e.g., '14:30'

    conn = get_db_connection()
    query = '''
        SELECT t.id as timetable_id, t.subject_id, t.teacher_id, t.room, 
               s.subject_name, t.start_time, t.end_time
        FROM timetable t
        JOIN subjects s ON t.subject_id = s.id
        WHERE t.day = ? 
        AND t.start_time <= ? 
        AND t.end_time >= ?
    '''
    params = [current_day, current_time, current_time]
    
    if teacher_id:
        query += ' AND t.teacher_id = ?'
        params.append(teacher_id)
        
    lecture = conn.execute(query, params).fetchone()
    conn.close()
    
    if lecture:
        return dict(lecture)
    return None

def get_teacher_timetable(teacher_id):
    """
    Get full weekly timetable for a specific teacher.
    """
    conn = get_db_connection()
    query = '''
        SELECT t.id as timetable_id, t.day, t.start_time, t.end_time, t.room,
               s.subject_name
        FROM timetable t
        JOIN subjects s ON t.subject_id = s.id
        WHERE t.teacher_id = ?
        ORDER BY 
            CASE t.day
                WHEN 'Monday' THEN 1
                WHEN 'Tuesday' THEN 2
                WHEN 'Wednesday' THEN 3
                WHEN 'Thursday' THEN 4
                WHEN 'Friday' THEN 5
                WHEN 'Saturday' THEN 6
                WHEN 'Sunday' THEN 7
            END, t.start_time
    '''
    timetable = conn.execute(query, (teacher_id,)).fetchall()
    conn.close()
    return [dict(row) for row in timetable]

def get_todays_lectures(teacher_id):
    """
    Get all lectures for the current day for a specific teacher.
    """
    now = datetime.now()
    current_day = now.strftime('%A')
    
    conn = get_db_connection()
    query = '''
        SELECT t.id as timetable_id, t.start_time, t.end_time, t.room, 
               s.subject_name
        FROM timetable t
        JOIN subjects s ON t.subject_id = s.id
        WHERE t.day = ? AND t.teacher_id = ?
        ORDER BY t.start_time
    '''
    lectures = conn.execute(query, (current_day, teacher_id)).fetchall()
    conn.close()
    return [dict(row) for row in lectures]

def get_lecture_stats(teacher_id):
    """
    Calculate stats: total today, completed, pending based on time.
    """
    todays_lectures = get_todays_lectures(teacher_id)
    total = len(todays_lectures)
    completed = 0
    pending = 0
    
    now = datetime.now()
    current_time = now.strftime('%H:%M')
    
    for lecture in todays_lectures:
        if lecture['end_time'] < current_time:
            completed += 1
        else:
            pending += 1
            
    return {
        'total': total,
        'completed': completed,
        'pending': pending,
        'current_time_raw': current_time
    }

def register_lecture_session(teacher_id):
    """
    Checks if a class is happening right now for the teacher.
    If so, verifies if a corresponding 'lectures' session exists in the DB for today.
    Creates one if it doesn't exist, returning the lecture_id to attach attendance records to.
    """
    current_class = get_current_lecture(teacher_id)
    if not current_class:
        return None  # No class is currently running
        
    now = datetime.now()
    today_date = now.strftime('%Y-%m-%d')
    
    conn = get_db_connection()
    try:
        # Check if we already created a lecture instance for today's specific class
        existing_lecture = conn.execute('''
            SELECT id FROM lectures 
            WHERE subject_id = ? AND teacher_id = ? AND date = ? AND start_time = ?
        ''', (current_class['subject_id'], teacher_id, today_date, current_class['start_time'])).fetchone()
        
        if existing_lecture:
            return existing_lecture['id']
            
        # Create a new lecture session instance
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO lectures (subject_id, teacher_id, date, start_time, end_time)
            VALUES (?, ?, ?, ?, ?)
        ''', (current_class['subject_id'], teacher_id, today_date, 
              current_class['start_time'], current_class['end_time']))
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()

def update_lecture_time(timetable_id, teacher_id, new_start, new_end, new_day=None):
    """
    Updates the start/end time of a specific lecture in the weekly timetable.
    """
    conn = get_db_connection()
    try:
        if new_day:
            conn.execute('''
                UPDATE timetable 
                SET start_time = ?, end_time = ?, day = ?
                WHERE id = ? AND teacher_id = ?
            ''', (new_start, new_end, new_day, timetable_id, teacher_id))
        else:
            conn.execute('''
                UPDATE timetable 
                SET start_time = ?, end_time = ?
                WHERE id = ? AND teacher_id = ?
            ''', (new_start, new_end, timetable_id, teacher_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"Error updating timetable: {e}")
        return False
    finally:
        conn.close()
