from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import UserMixin, login_user, login_required, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
import sqlite3
import os

auth_bp = Blueprint('auth', __name__)
DB_FILE = 'attendance_system.db'

def get_db_connection():
    # Helper to get a database connection
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

class Teacher(UserMixin):
    """Teacher model for Flask-Login"""
    def __init__(self, id, name, email):
        self.id = id
        self.name = name
        self.email = email

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db_connection()
        teacher_record = conn.execute('SELECT * FROM teachers WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        # Verify user and password
        if teacher_record and check_password_hash(teacher_record['password'], password):
            user = Teacher(
                id=teacher_record['id'], 
                name=teacher_record['name'], 
                email=teacher_record['email']
            )
            login_user(user)
            # Redirect to the main dashboard after login
            return redirect(url_for('dashboard')) 
        else:
            flash('Invalid email or password. Please try again.', 'error')
            
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

# Utility route to add a default admin/teacher if needed (for initial setup)
@auth_bp.route('/setup_admin')
def setup_admin():
    conn = get_db_connection()
    # Check if any teachers exist
    teacher = conn.execute('SELECT * FROM teachers LIMIT 1').fetchone()
    if not teacher:
        hashed_pw = generate_password_hash('password123', method='pbkdf2:sha256')
        conn.execute('INSERT INTO teachers (name, email, password) VALUES (?, ?, ?)',
                     ('Admin Teacher', 'admin@example.com', hashed_pw))
        conn.commit()
        conn.close()
        return "Default teacher created. Email: admin@example.com / Password: password123"
    conn.close()
    return "Teachers already exist. Setup skipped."

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db_connection()
        # Check if email already registered
        existing_teacher = conn.execute('SELECT * FROM teachers WHERE email = ?', (email,)).fetchone()
        
        if existing_teacher:
            flash('Email already registered! Please log in.', 'error')
            conn.close()
            return redirect(url_for('auth.register'))
            
        hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
        try:
            conn.execute('INSERT INTO teachers (name, email, password) VALUES (?, ?, ?)', (name, email, hashed_pw))
            conn.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            flash('Error occurred during registration.', 'error')
        finally:
            conn.close()
            
    return render_template('teacher_register.html')
