import sqlite3
import datetime
import pandas as pd
from fpdf import FPDF
import os

DB_FILE = 'attendance_system.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def get_student_by_roll(roll_number):
    conn = get_db_connection()
    student = conn.execute("SELECT id, name FROM students WHERE roll_number = ?", (roll_number,)).fetchone()
    conn.close()
    return student

def mark_attendance(student_id, lecture_id, confidence):
    """
    Inserts a record into the attendance table if it doesn't already exist.
    """
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db_connection()
    try:
        # Check duplicate first as requested
        existing = conn.execute(
            "SELECT * FROM attendance WHERE student_id=? AND lecture_id=?", 
            (student_id, lecture_id)
        ).fetchone()

        if existing:
            return False # Duplicate prevented
            
        conn.execute(
            "INSERT INTO attendance (student_id, lecture_id, timestamp, status, confidence) VALUES (?, ?, ?, ?, ?)",
            (student_id, lecture_id, now, "Present", confidence)
        )
        conn.commit()
        return True
    except Exception as e:
        print("Error marking attendance:", e)
        return False
    finally:
        conn.close()

def _get_attendance_df(lecture_id=None, date_filter=None):
    conn = get_db_connection()
    query = '''
        SELECT a.id, s.name, s.roll_number, l.date as lecture_date, a.timestamp as time, a.status, a.confidence
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        JOIN lectures l ON a.lecture_id = l.id
    '''
    
    conditions = []
    params = []
    
    if lecture_id:
        conditions.append("a.lecture_id = ?")
        params.append(lecture_id)
    if date_filter:
        conditions.append("l.date = ?")
        params.append(date_filter)
        
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
        
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

def export_csv(lecture_id=None, date_filter=None):
    df = _get_attendance_df(lecture_id, date_filter)
    path = "attendance_export.csv"
    df.to_csv(path, index=False)
    return path

def export_excel(lecture_id=None, date_filter=None):
    df = _get_attendance_df(lecture_id, date_filter)
    path = "attendance_export.xlsx"
    df.to_excel(path, index=False, engine='openpyxl')
    return path

def export_pdf(lecture_id=None, date_filter=None):
    df = _get_attendance_df(lecture_id, date_filter)
    path = "attendance_export.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)

    pdf.cell(200, 10, txt="Smart Attendance Report", ln=True, align="C")
    if date_filter:
        pdf.cell(200, 10, txt=f"Date: {date_filter}", ln=True, align="C")
    pdf.ln(10)

    pdf.set_font("Arial", 'B', 10)
    cols = ['Name', 'Roll Number', 'Date', 'Time', 'Status', 'Conf']
    col_widths = [45, 35, 25, 45, 20, 15]

    for i, col in enumerate(cols):
        pdf.cell(col_widths[i], 10, str(col), border=1)
    pdf.ln()

    pdf.set_font("Arial", '', 10)
    for index, row in df.iterrows():
        pdf.cell(col_widths[0], 10, str(row['name'])[:20], border=1)
        pdf.cell(col_widths[1], 10, str(row['roll_number']), border=1)
        pdf.cell(col_widths[2], 10, str(row['lecture_date']), border=1)
        pdf.cell(col_widths[3], 10, str(row['time'])[:19], border=1)
        pdf.cell(col_widths[4], 10, str(row['status']), border=1)
        
        conf = f"{row['confidence']:.1f}%" if pd.notnull(row['confidence']) else "N/A"
        pdf.cell(col_widths[5], 10, conf, border=1)
        pdf.ln()

    pdf.output(path)
    return path
