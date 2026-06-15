import sqlite3
from hashlib import sha256

DB_NAME = "chatbot.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # جدول الطلاب
    c.execute('''
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT,
            password_hash TEXT,
            specialization TEXT DEFAULT '',
            email TEXT DEFAULT '',
            warnings_count INTEGER DEFAULT 0
        )
    ''')

    try:
        c.execute("ALTER TABLE students ADD COLUMN email TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    try:
        c.execute("ALTER TABLE students ADD COLUMN warnings_count INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass

    # جدول الرسائل
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            sender TEXT,
            text TEXT,
            sent_at DATETIME,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')
    
    # جدول المواد المحفوظة
    c.execute('''
        CREATE TABLE IF NOT EXISTS student_courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            course_code TEXT NOT NULL,
            course_name TEXT NOT NULL,
            credits INTEGER NOT NULL DEFAULT 3,
            status TEXT NOT NULL,
            grade TEXT DEFAULT NULL,
            gpa REAL,
            level INTEGER DEFAULT 0,
            semester INTEGER DEFAULT 0,
            attempt_count INTEGER DEFAULT 1,
            saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')

    try:
        c.execute("ALTER TABLE student_courses ADD COLUMN grade TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE student_courses ADD COLUMN level INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE student_courses ADD COLUMN semester INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE student_courses ADD COLUMN attempt_count INTEGER DEFAULT 1")
    except sqlite3.OperationalError:
        pass
    
    # جدول المواد الاختيارية
    c.execute('''
        CREATE TABLE IF NOT EXISTS electives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            course_code TEXT NOT NULL,
            course_name TEXT NOT NULL,
            credits INTEGER NOT NULL DEFAULT 3,
            phase TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')

    # جدول سجل التحذيرات
    c.execute('''
        CREATE TABLE IF NOT EXISTS warning_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            student_email TEXT NOT NULL,
            gpa REAL NOT NULL,
            warning_number INTEGER NOT NULL,
            email_sent INTEGER NOT NULL DEFAULT 0,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')

    # جدول سجل SGPA لكل سيمستر
    c.execute('''
        CREATE TABLE IF NOT EXISTS semester_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            semester_key TEXT NOT NULL,
            sgpa REAL NOT NULL,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')

    # ===== جدول عدادات الإنذار (جديد) =====
    # بيتتبع كل قاعدة من القواعد الثلاث بشكل منفصل
    c.execute('''
        CREATE TABLE IF NOT EXISTS dismissal_counters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL UNIQUE,
            -- قاعدة 1: متتالية < 2.0
            consecutive_below_2 INTEGER DEFAULT 0,
            -- قاعدة 2: متتالية < 1.0  
            consecutive_below_1 INTEGER DEFAULT 0,
            -- قاعدة 3: غير متتالية < 1.7
            total_below_1_7 INTEGER DEFAULT 0,
            -- هل اتفصل؟
            is_dismissed INTEGER DEFAULT 0,
            dismiss_reason TEXT DEFAULT '',
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')

    # جدول الجدول الأسبوعي
    c.execute('''
        CREATE TABLE IF NOT EXISTS schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            course_name TEXT NOT NULL,
            day TEXT NOT NULL,
            time TEXT NOT NULL,
            room TEXT DEFAULT '',
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')
    
    conn.commit()
    conn.close()

def execute(query, params=()):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(query, params)
    conn.commit()
    conn.close()

def fetchone(query, params=()):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(query, params)
    result = c.fetchone()
    conn.close()
    return result

def fetchall(query, params=()):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(query, params)
    result = c.fetchall()
    conn.close()
    return result

init_db()