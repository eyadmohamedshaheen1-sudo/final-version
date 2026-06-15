from flask import Flask, request, jsonify, send_from_directory, session, redirect
from flask_cors import CORS
import db
from gpa_calculator_api_safe import calculate_gpa
from flask import render_template
from dulms_bot import get_dulms_answer
from smart_dulms_bot import get_smart_dulms_answer
from tree_builder import build_course_tree, get_all_courses, find_course_by_name
from course import Course
from datetime import datetime
import os
from hashlib import sha256
from prereq import PREREQUISITES
import Application.recommender as recommender
from email_service import SENDER_EMAIL, SENDER_PASSWORD

app = Flask(__name__)
app.secret_key = 'your_secret_key_change_in_production'
CORS(app, supports_credentials=True)

root = build_course_tree()

def build_course_lookup():
    from Application.course_data import get_all_courses_flat
    flat = get_all_courses_flat()
    return {c['name']: c for c in flat}

course_lookup = {}

@app.before_request
def ensure_lookup():
    global course_lookup
    if not course_lookup:
        try:
            course_lookup = build_course_lookup()
        except:
            pass

GRADE_POINTS = {
    "A+": 4.0, "A": 4.0, "A-": 3.7,
    "B+": 3.3, "B": 3.0, "B-": 2.7,
    "C+": 2.3, "C": 2.0, "C-": 1.7,
    "D+": 1.3, "D": 1.0, "F": 0.0
}

def calculate_sgpa(courses):
    total_points = 0
    total_credits = 0
    for c in courses:
        grade = c.get("grade")
        credits = c.get("credits", 3)
        if grade and grade in GRADE_POINTS:
            total_points += GRADE_POINTS[grade] * credits
            total_credits += credits
    if total_credits == 0:
        return None
    return round(total_points / total_credits, 2)

def is_parent():
    return session.get('role') == 'parent'

def get_semesters_sgpa(courses_list):
    semesters = {}
    for c in courses_list:
        name = c.get("name")
        grade = c.get("grade")
        credits = c.get("credits", 3)
        if not grade or grade not in GRADE_POINTS:
            continue
        course_info = course_lookup.get(name)
        if not course_info:
            continue
        level = course_info.get('level', 0)
        semester = course_info.get('semester', 0)
        if level == 0 or semester == 0:
            continue
        key = f"L{level}S{semester}"
        if key not in semesters:
            semesters[key] = []
        semesters[key].append({"credits": credits, "grade": grade})
    return {key: calculate_sgpa(courses) for key, courses in semesters.items()}

# ===== إرسال إيميل مخصص =====
def send_custom_email(student_email, student_id, subject, body_html):
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SENDER_EMAIL
        msg["To"] = student_email

        full_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background: #f7fafc; padding: 30px;">
            <div style="max-width:600px; margin:auto; background:white; border-radius:10px; overflow:hidden; box-shadow:0 2px 10px rgba(0,0,0,0.1);">
                <div style="background:#0d2a4d; padding:20px 30px; text-align:center;">
                    <h2 style="color:white; margin:0;">Delta University</h2>
                    <p style="color:#90cdf4; margin:5px 0 0;">Academic Affairs Office</p>
                </div>
                <div style="padding:30px;">
                    <p>Dear Student <strong>{student_id}</strong>,</p>
                    {body_html}
                    <hr style="border:none; border-top:1px solid #e2e8f0; margin:20px 0;">
                    <p style="color:#718096; font-size:13px;">Automated message — Delta University Academic Guide System. Please do not reply.</p>
                </div>
                <div style="background:#f0f4f8; padding:15px 30px; text-align:center;">
                    <p style="color:#a0aec0; font-size:12px; margin:0;">© 2025 Delta University</p>
                </div>
            </div>
        </body>
        </html>
        """
        msg.attach(MIMEText(full_html, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, student_email, msg.as_string())
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False

# ===== بناء محتوى الإيميل حسب القاعدة =====
def build_email_content(rule, counter_val, max_val, sgpa, is_dismissed):
    remaining = max_val - counter_val

    if rule == "below_2":
        threshold = "2.0"
        rule_desc = "consecutive semesters"
        color = "#c53030"
        if is_dismissed:
            subject = f"🚫 Academic Dismissal Notice | Student"
            body = f"""
            <h3 style="color:#991b1b;">🚫 Academic Dismissal</h3>
            <p style="color:#991b1b; font-weight:bold; font-size:16px;">
                You have completed <strong>6 consecutive semesters</strong> with SGPA below 2.0.
            </p>
            <p>Your current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <p style="color:#c53030; font-weight:bold;">You have been academically dismissed. Please contact the Academic Affairs Office immediately.</p>
            """
        else:
            subject = f"⚠️ Academic Warning — SGPA Below 2.0 | Student"
            body = f"""
            <h3 style="color:{color};">⚠️ Academic Warning</h3>
            <p>Your SGPA has been below <strong>2.0</strong> for <strong>{counter_val} consecutive semester(s)</strong>.</p>
            <p>Current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <div style="background:#fff5f5; padding:12px; border-radius:8px; border-left:4px solid {color}; margin:15px 0;">
                <p style="margin:0; font-weight:600; color:{color};">
                    ⚠️ {remaining} more consecutive semester(s) below 2.0 will result in academic dismissal.
                </p>
            </div>
            <p>Please contact your academic advisor immediately to discuss an improvement plan.</p>
            """

    elif rule == "below_1":
        threshold = "1.0"
        color = "#7f1d1d"
        if is_dismissed:
            subject = f"🚫 Academic Dismissal Notice — Critical GPA | Student"
            body = f"""
            <h3 style="color:#7f1d1d;">🚫 Academic Dismissal — Critical GPA</h3>
            <p style="color:#7f1d1d; font-weight:bold; font-size:16px;">
                You have completed <strong>4 consecutive semesters</strong> with SGPA below 1.0.
            </p>
            <p>Your current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <p style="color:#991b1b; font-weight:bold;">You have been academically dismissed due to critically low academic performance. Contact Academic Affairs immediately.</p>
            """
        else:
            subject = f"🚨 Critical Warning — SGPA Below 1.0 | Student"
            body = f"""
            <h3 style="color:#7f1d1d;">🚨 Critical Academic Warning</h3>
            <p>Your SGPA has dropped below <strong>1.0</strong> for <strong>{counter_val} consecutive semester(s)</strong>.</p>
            <p>Current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <div style="background:#fff5f5; padding:12px; border-radius:8px; border-left:4px solid #7f1d1d; margin:15px 0;">
                <p style="margin:0; font-weight:700; color:#7f1d1d;">
                    🚨 CRITICAL: {remaining} more consecutive semester(s) below 1.0 will result in immediate academic dismissal.
                </p>
            </div>
            <p><strong>You must meet with your academic advisor immediately.</strong></p>
            """

    elif rule == "below_1_7":
        color = "#c05621"
        if is_dismissed:
            subject = f"🚫 Academic Dismissal Notice — Repeated Low GPA | Student"
            body = f"""
            <h3 style="color:#c05621;">🚫 Academic Dismissal — Repeated Low Performance</h3>
            <p style="color:#c05621; font-weight:bold; font-size:16px;">
                You have accumulated <strong>6 semesters</strong> with SGPA below 1.7.
            </p>
            <p>Your current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <p style="color:#c05621; font-weight:bold;">You have been academically dismissed. Please contact the Academic Affairs Office immediately.</p>
            """
        else:
            subject = f"⚠️ Academic Warning — Repeated Low GPA (Below 1.7) | Student"
            body = f"""
            <h3 style="color:{color};">⚠️ Academic Warning — Repeated Low Performance</h3>
            <p>Your SGPA has been below <strong>1.7</strong> in <strong>{counter_val} semester(s)</strong> (not necessarily consecutive).</p>
            <p>Current SGPA: <strong style="color:#e53e3e;">{sgpa:.2f}</strong></p>
            <div style="background:#fffaf0; padding:12px; border-radius:8px; border-left:4px solid {color}; margin:15px 0;">
                <p style="margin:0; font-weight:600; color:{color};">
                    ⚠️ {remaining} more semester(s) with SGPA below 1.7 will result in academic dismissal.
                </p>
            </div>
            <p>Please work with your academic advisor to improve your performance.</p>
            """

    return subject, body

# ===== نظام الإنذار الكامل =====
def process_dismissal_warnings(student_id, new_semesters_sgpa):
    # حدّث سجلات السيمسترات
    for key, sgpa in new_semesters_sgpa.items():
        if sgpa is None:
            continue
        existing = db.fetchone(
            "SELECT id FROM semester_records WHERE student_id = ? AND semester_key = ?",
            (student_id, key)
        )
        if existing:
            db.execute(
                "UPDATE semester_records SET sgpa = ?, recorded_at = ? WHERE student_id = ? AND semester_key = ?",
                (sgpa, datetime.now(), student_id, key)
            )
        else:
            db.execute(
                "INSERT INTO semester_records (student_id, semester_key, sgpa) VALUES (?, ?, ?)",
                (student_id, key, sgpa)
            )

    records = db.fetchall(
        "SELECT semester_key, sgpa FROM semester_records WHERE student_id = ? ORDER BY semester_key ASC",
        (student_id,)
    )

    if not records:
        return None, None, False

    sgpa_list = [(r[0], r[1]) for r in records]

    # ===== احسب العدادات =====
    # قاعدة 1: متتالية < 2.0
    consecutive_below_2 = 0
    for _, sgpa in sgpa_list:
        if sgpa < 2.0:
            consecutive_below_2 += 1
        else:
            consecutive_below_2 = 0

    # قاعدة 2: متتالية < 1.0
    consecutive_below_1 = 0
    for _, sgpa in sgpa_list:
        if sgpa < 1.0:
            consecutive_below_1 += 1
        else:
            consecutive_below_1 = 0

    # قاعدة 3: غير متتالية < 1.7
    total_below_1_7 = sum(1 for _, sgpa in sgpa_list if sgpa < 1.7)

    # أقل SGPA حالية
    min_sgpa = min([s for _, s in sgpa_list if s is not None], default=0)

    # ===== احفظ العدادات =====
    existing_counter = db.fetchone(
        "SELECT id, is_dismissed FROM dismissal_counters WHERE student_id = ?",
        (student_id,)
    )

    if existing_counter:
        if existing_counter[1]:
            return "🚫 You have been academically dismissed. Please contact Academic Affairs.", "dismissed", False
        db.execute(
            """UPDATE dismissal_counters SET 
               consecutive_below_2=?, consecutive_below_1=?, total_below_1_7=?, last_updated=?
               WHERE student_id=?""",
            (consecutive_below_2, consecutive_below_1, total_below_1_7, datetime.now(), student_id)
        )
    else:
        db.execute(
            """INSERT INTO dismissal_counters 
               (student_id, consecutive_below_2, consecutive_below_1, total_below_1_7) 
               VALUES (?, ?, ?, ?)""",
            (student_id, consecutive_below_2, consecutive_below_1, total_below_1_7)
        )

    # ===== تحديد القاعدة الأشد =====
    warning_message = None
    warning_type = None
    active_rule = None
    is_dismissed_now = False

    # فصل نهائي؟
    if consecutive_below_1 >= 4:
        is_dismissed_now = True
        active_rule = "below_1"
        warning_message = "🚫 ACADEMIC DISMISSAL: 4 consecutive semesters with SGPA below 1.0."
        warning_type = "dismissed"
        db.execute(
            "UPDATE dismissal_counters SET is_dismissed=1, dismiss_reason=? WHERE student_id=?",
            ("4 consecutive semesters with SGPA below 1.0", student_id)
        )
    elif consecutive_below_2 >= 6:
        is_dismissed_now = True
        active_rule = "below_2"
        warning_message = "🚫 ACADEMIC DISMISSAL: 6 consecutive semesters with SGPA below 2.0."
        warning_type = "dismissed"
        db.execute(
            "UPDATE dismissal_counters SET is_dismissed=1, dismiss_reason=? WHERE student_id=?",
            ("6 consecutive semesters with SGPA below 2.0", student_id)
        )
    elif total_below_1_7 >= 6:
        is_dismissed_now = True
        active_rule = "below_1_7"
        warning_message = "🚫 ACADEMIC DISMISSAL: 6 semesters with SGPA below 1.7."
        warning_type = "dismissed"
        db.execute(
            "UPDATE dismissal_counters SET is_dismissed=1, dismiss_reason=? WHERE student_id=?",
            ("6 semesters with SGPA below 1.7", student_id)
        )

    # تحذيرات (مش فصل لسه) - نختار الأشد
    elif consecutive_below_1 > 0:
        active_rule = "below_1"
        remaining = 4 - consecutive_below_1
        warning_message = f"🚨 CRITICAL WARNING: SGPA below 1.0 for {consecutive_below_1} consecutive semester(s). {remaining} more = dismissal!"
        warning_type = "warning"
    elif consecutive_below_2 > 0:
        active_rule = "below_2"
        remaining = 6 - consecutive_below_2
        warning_message = f"⚠️ WARNING: SGPA below 2.0 for {consecutive_below_2} consecutive semester(s). {remaining} more = dismissal."
        warning_type = "warning"
    elif total_below_1_7 > 0:
        active_rule = "below_1_7"
        remaining = 6 - total_below_1_7
        warning_message = f"⚠️ WARNING: SGPA below 1.7 in {total_below_1_7} semester(s). {remaining} more = dismissal."
        warning_type = "warning"

    # ===== ابعت الإيميل =====
    email_sent = False
    if warning_message and active_rule:
        student_row = db.fetchone(
            "SELECT email, warnings_count FROM students WHERE student_id = ?",
            (student_id,)
        )
        if student_row:
            student_email = student_row[0]
            warnings_count = (student_row[1] or 0) + 1
            db.execute(
                "UPDATE students SET warnings_count = ? WHERE student_id = ?",
                (warnings_count, student_id)
            )

            # اختر العداد الصح حسب القاعدة
            if active_rule == "below_1":
                counter_val = consecutive_below_1
                max_val = 4
            elif active_rule == "below_2":
                counter_val = consecutive_below_2
                max_val = 6
            else:
                counter_val = total_below_1_7
                max_val = 6

            if student_email and "@" in student_email:
                subject, body = build_email_content(active_rule, counter_val, max_val, min_sgpa, is_dismissed_now)
                subject += f" | {student_id}"
                email_sent = send_custom_email(student_email, student_id, subject, body)

                db.execute(
                    """INSERT INTO warning_logs (student_id, student_email, gpa, warning_number, email_sent, sent_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (student_id, student_email, min_sgpa, warnings_count, 1 if email_sent else 0, datetime.now())
                )

    return warning_message, warning_type, email_sent

# ----------------------------
# Authentication
# ----------------------------
@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()
    student_id = data.get("student_id")
    password = data.get("password")
    if not student_id or not password:
        return jsonify({"error": "Student ID and password are required"}), 400
    password_hash = sha256(password.encode()).hexdigest()
    existing = db.fetchone("SELECT * FROM students WHERE student_id = ?", (student_id,))
    if existing:
        return jsonify({"error": "Student ID already exists"}), 409
    db.execute("INSERT INTO students (student_id, name, password_hash) VALUES (?, ?, ?)",
               (student_id, student_id, password_hash))
    return jsonify({"status": "success", "message": "Account created!"}), 201

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    student_id = data.get("student_id")
    password = data.get("password")
    role = data.get("role", "student")
    if not student_id or not password:
        return jsonify({"error": "Student ID and password are required"}), 400
    password_hash = sha256(password.encode()).hexdigest()
    student = db.fetchone("SELECT * FROM students WHERE student_id = ? AND password_hash = ?",
                          (student_id, password_hash))
    if not student:
        return jsonify({"error": "Invalid Student ID or password"}), 401
    session['student_id'] = student_id
    session['role'] = role
    if role == 'parent':
        return jsonify({"status": "success", "message": "Logged in as Parent!", "student_id": student_id, "role": "parent", "redirect": "/dashboard"}), 200
    return jsonify({"status": "success", "message": "Logged in!", "student_id": student_id, "role": "student", "redirect": "/chat"}), 200

@app.route("/logout", methods=["POST"])
def logout():
    session.pop('student_id', None)
    session.pop('role', None)
    return jsonify({"status": "success", "message": "Logged out!"}), 200

@app.route("/auth-status", methods=["GET"])
def auth_status():
    if 'student_id' in session:
        return jsonify({"logged_in": True, "student_id": session['student_id'], "role": session.get('role', 'student')}), 200
    return jsonify({"logged_in": False}), 200

# ----------------------------
# Pages
# ----------------------------
@app.route('/progress')
def progress_page():
    if 'student_id' in session and is_parent(): return redirect('/dashboard')
    return render_template('progress.html')

@app.route('/dashboard')
def dashboard_page():
    return render_template('dashboard.html')

@app.route('/electives')
def electives_page():
    if 'student_id' in session and is_parent(): return redirect('/dashboard')
    return render_template('electives.html')

@app.route('/chat')
def chat_page():
    if 'student_id' in session and is_parent(): return redirect('/dashboard')
    return render_template('chat.html')

@app.route('/choose-resolution')
def choose_resolution_page():
    if 'student_id' in session and is_parent(): return redirect('/dashboard')
    return render_template('choose-resolution.html')

@app.route('/schedule')
def schedule_page():
    if 'student_id' in session and is_parent(): return redirect('/dashboard')
    return render_template('schedule.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/signup')
def signup_page():
    return render_template('signup.html')

@app.route('/')
def serve_index():
    return render_template('index.html')

# ----------------------------
# Email + Student Info
# ----------------------------
@app.route("/update-email", methods=["POST"])
def update_email():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    if is_parent(): return jsonify({"error": "Parents cannot update email"}), 403
    data = request.get_json()
    email = data.get("email", "").strip()
    if not email or "@" not in email: return jsonify({"error": "Invalid email address"}), 400
    db.execute("UPDATE students SET email = ? WHERE student_id = ?", (email, session['student_id']))
    return jsonify({"status": "success", "message": "Email saved successfully!"}), 200

@app.route("/student-info", methods=["GET"])
def student_info():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    row = db.fetchone("SELECT student_id, email, warnings_count FROM students WHERE student_id = ?", (student_id,))
    if not row: return jsonify({"error": "Student not found"}), 404
    counter = db.fetchone(
        "SELECT consecutive_below_2, consecutive_below_1, total_below_1_7, is_dismissed, dismiss_reason FROM dismissal_counters WHERE student_id = ?",
        (student_id,)
    )
    dismissal_info = None
    if counter:
        dismissal_info = {
            "consecutive_below_2": counter[0] or 0,
            "consecutive_below_1": counter[1] or 0,
            "total_below_1_7": counter[2] or 0,
            "is_dismissed": bool(counter[3]),
            "dismiss_reason": counter[4] or ""
        }
    return jsonify({
        "student_id": row[0], "email": row[1] or "",
        "warnings_count": row[2] or 0,
        "role": session.get('role', 'student'),
        "dismissal_info": dismissal_info
    }), 200

@app.route("/warning-logs", methods=["GET"])
def warning_logs():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    rows = db.fetchall(
        "SELECT id, student_email, gpa, warning_number, email_sent, sent_at FROM warning_logs WHERE student_id = ? ORDER BY sent_at DESC",
        (student_id,)
    )
    return jsonify([{"id": r[0], "student_email": r[1], "gpa": r[2], "warning_number": r[3], "email_sent": bool(r[4]), "sent_at": r[5]} for r in rows]), 200

# ----------------------------
# GPA Summary
# ----------------------------
@app.route("/gpa-summary", methods=["GET"])
def gpa_summary():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    rows = db.fetchall(
        "SELECT course_name, credits, grade FROM student_courses WHERE student_id = ? AND status = 'saved' AND grade IS NOT NULL AND grade != ''",
        (student_id,)
    )
    semesters = {}
    for row in rows:
        name, credits, grade = row
        course_info = course_lookup.get(name)
        if not course_info: continue
        level = course_info.get('level', 0)
        semester = course_info.get('semester', 0)
        if level == 0 or semester == 0: continue
        key = f"L{level}S{semester}"
        if key not in semesters:
            semesters[key] = {"level": level, "semester": semester, "courses": []}
        semesters[key]["courses"].append({"credits": credits, "grade": grade, "name": name})
    result = []
    all_courses = []
    for key, data in sorted(semesters.items()):
        sgpa = calculate_sgpa(data["courses"])
        result.append({"key": key, "level": data["level"], "semester": data["semester"], "sgpa": sgpa, "courses": data["courses"]})
        all_courses.extend(data["courses"])
    cgpa = calculate_sgpa(all_courses)
    return jsonify({"semesters": result, "cgpa": cgpa}), 200

# ----------------------------
# Electives
# ----------------------------
@app.route('/save-electives', methods=['POST'])
def save_electives():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    if is_parent(): return jsonify({"error": "Parents cannot save electives"}), 403
    data = request.get_json()
    student_id = session['student_id']
    db.execute("DELETE FROM electives WHERE student_id = ?", (student_id,))
    for course in data.get('phase1', []):
        db.execute("INSERT INTO electives (student_id, course_code, course_name, credits, phase) VALUES (?, ?, ?, ?, ?)",
                   (student_id, course['code'], course['name'], course['credits'], 'phase1'))
    for course in data.get('phase2', []):
        db.execute("INSERT INTO electives (student_id, course_code, course_name, credits, phase) VALUES (?, ?, ?, ?, ?)",
                   (student_id, course['code'], course['name'], course['credits'], 'phase2'))
    specialization = data.get('specialization', '')
    db.execute("UPDATE students SET specialization = ? WHERE student_id = ?", (specialization, student_id))
    return jsonify({"status": "success"})

@app.route('/load-electives', methods=['GET'])
def load_electives():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    rows = db.fetchall("SELECT course_code, course_name, credits, phase FROM electives WHERE student_id = ?", (student_id,))
    phase1 = []
    phase2 = []
    for row in rows:
        course = {"code": row[0], "name": row[1], "credits": row[2]}
        if row[3] == 'phase1': phase1.append(course)
        else: phase2.append(course)
    spec_row = db.fetchone("SELECT specialization FROM students WHERE student_id = ?", (student_id,))
    specialization = spec_row[0] if spec_row else ""
    return jsonify({"phase1": phase1, "phase2": phase2, "specialization": specialization})

# ----------------------------
# GPA Simulation
# ----------------------------
@app.route("/simulate-gpa", methods=["POST"])
def simulate_gpa():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    data = request.get_json()
    goal_gpa = data.get("goal_gpa")
    if not goal_gpa or float(goal_gpa) <= 0 or float(goal_gpa) > 4:
        return jsonify({"error": "Invalid goal GPA"}), 400
    try:
        goal_gpa = float(goal_gpa)
    except:
        return jsonify({"error": "Invalid goal GPA format"}), 400
    student_id = session['student_id']
    courses = db.fetchall("SELECT course_name, credits FROM student_courses WHERE student_id = ? AND status = 'saved'", (student_id,))
    if not courses: return jsonify({"error": "No completed courses found"}), 400
    total_credits = sum(c[1] for c in courses)
    current_gpa_row = db.fetchone("SELECT gpa FROM student_courses WHERE student_id = ? AND gpa IS NOT NULL ORDER BY saved_at DESC LIMIT 1", (student_id,))
    current_gpa = current_gpa_row[0] if current_gpa_row else 2.0
    completed_semesters = max(1, total_credits // 15)
    remaining_semesters = max(1, 8 - completed_semesters)
    required_gpa = ((goal_gpa * (completed_semesters + remaining_semesters)) - (current_gpa * completed_semesters)) / remaining_semesters
    if required_gpa > 4.0 or required_gpa < 0.0:
        max_possible_gpa = (current_gpa * completed_semesters + 4.0 * remaining_semesters) / (completed_semesters + remaining_semesters)
        return jsonify({"current_gpa": round(current_gpa, 2), "goal_gpa": round(goal_gpa, 2), "completed_semesters": completed_semesters, "remaining_semesters": remaining_semesters, "required_gpa_per_semester": round(min(4.0, required_gpa), 2), "is_achievable": False, "max_possible_gpa": round(max_possible_gpa, 2)})
    return jsonify({"current_gpa": round(current_gpa, 2), "goal_gpa": round(goal_gpa, 2), "completed_semesters": completed_semesters, "remaining_semesters": remaining_semesters, "required_gpa_per_semester": round(required_gpa, 2), "is_achievable": True})

# ----------------------------
# Course Management
# ----------------------------
@app.route("/save-courses", methods=["POST"])
def save_courses():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    if is_parent(): return jsonify({"error": "Parents cannot save courses"}), 403
    data = request.get_json()
    courses = data.get("courses", [])
    gpa = data.get("gpa")
    specialization = data.get("specialization", "")
    student_id = session['student_id']

    old_courses = db.fetchall("SELECT course_name, attempt_count FROM student_courses WHERE student_id = ?", (student_id,))
    old_attempts = {row[0]: row[1] for row in old_courses}

    db.execute("DELETE FROM student_courses WHERE student_id = ?", (student_id,))

    for course in courses:
        c = find_course_by_name(root, course["name"])
        credits = c.hours if c else 3
        grade = course.get("grade", None)
        level = 0
        semester = 0
        if course["name"] in course_lookup:
            info = course_lookup[course["name"]]
            level = info.get('level', 0)
            semester = info.get('semester', 0)
        elif c:
            level = c.level
            semester = c.semester
        attempt_count = old_attempts.get(course["name"], 1)
        db.execute(
            """INSERT INTO student_courses 
               (student_id, course_code, course_name, credits, status, grade, gpa, level, semester, attempt_count) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (student_id, course["code"], course["name"], credits, course["status"], grade, gpa, level, semester, attempt_count)
        )

    if specialization:
        db.execute("UPDATE students SET specialization = ? WHERE student_id = ?", (specialization, student_id))

    warning_message = ""
    warning_type = None
    email_sent = False

    saved_rows = db.fetchall(
        "SELECT course_name, credits, grade FROM student_courses WHERE student_id = ? AND status = 'saved' AND grade IS NOT NULL AND grade != ''",
        (student_id,)
    )
    saved_list = [{"name": r[0], "credits": r[1], "grade": r[2]} for r in saved_rows]
    semesters_sgpa = get_semesters_sgpa(saved_list)

    if semesters_sgpa:
        warning_message, warning_type, email_sent = process_dismissal_warnings(student_id, semesters_sgpa)

    return jsonify({
        "status": "success", "message": "Courses saved!",
        "warning_sent": email_sent,
        "warning_message": warning_message or "",
        "warning_type": warning_type
    }), 200

@app.route("/load-courses", methods=["GET"])
def load_courses():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    rows = db.fetchall(
        "SELECT course_code, course_name, status, gpa, grade, level, semester, attempt_count FROM student_courses WHERE student_id = ?",
        (student_id,)
    )
    courses = [{"code": r[0], "name": r[1], "status": r[2], "grade": r[4], "level": r[5], "semester": r[6], "attempt_count": r[7] or 1} for r in rows]
    gpa = rows[0][3] if rows else None
    return jsonify({"courses": courses, "gpa": gpa}), 200

# ----------------------------
# Retake
# ----------------------------
@app.route("/retake-course", methods=["POST"])
def retake_course():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    data = request.get_json()
    course_name = data.get("course_name")
    student_id = session['student_id']
    existing = db.fetchone(
        "SELECT attempt_count FROM student_courses WHERE student_id = ? AND course_name = ?",
        (student_id, course_name)
    )
    if existing:
        new_count = (existing[0] or 1) + 1
        db.execute(
            "UPDATE student_courses SET attempt_count = ? WHERE student_id = ? AND course_name = ?",
            (new_count, student_id, course_name)
        )
        return jsonify({"status": "success", "attempt_count": new_count}), 200
    return jsonify({"error": "Course not found"}), 404

# ----------------------------
# API Endpoints
# ----------------------------
@app.route("/courses", methods=["GET"])
def get_all_courses_route():
    from Application.course_data import get_all_courses_flat
    try:
        return jsonify(get_all_courses_flat())
    except Exception as e:
        return jsonify({"error": "Failed to load course catalog", "details": str(e)}), 500

@app.route("/recommend", methods=["POST"])
def recommend():
    data = request.get_json()
    if not data: return jsonify({"error": "No JSON data provided"}), 400
    gpa = data.get("gpa")
    completed = data.get("completed", [])
    if gpa is None: return jsonify({"error": "GPA is required"}), 400
    try:
        gpa = float(gpa)
    except: return jsonify({"error": "Invalid GPA value"}), 400
    student_id = session.get('student_id')
    specialization = ""
    if student_id:
        spec_row = db.fetchone("SELECT specialization FROM students WHERE student_id = ?", (student_id,))
        specialization = spec_row[0] if spec_row else ""
    if not specialization: specialization = "Core"
    try:
        recommended_courses = recommender.recommend_courses(completed, gpa, specialization)
    except Exception as e:
        return jsonify({"error": "Recommendation failed", "details": str(e)}), 500
    return jsonify([{"name": c.course_name, "code": c.course_code, "num": c.hours, "level": c.level, "semester": c.semester, "department": c.department, "impact_weight": recommender.GetWeight(c)} for c in recommended_courses])

@app.route("/all-course-names", methods=["GET"])
def all_course_names():
    return jsonify(get_all_courses(root))

@app.route("/chat_smart", methods=["POST"])
def chat_smart():
    if 'student_id' not in session: return jsonify({"response": "Please log in first."})
    if is_parent(): return jsonify({"response": "Parents do not have access to chat."}), 403
    data = request.get_json()
    user_message = data.get("message", "").strip()
    if not user_message: return jsonify({"response": "Please enter a message."})
    student_id = session['student_id']
    course_rows = db.fetchall("SELECT course_name FROM student_courses WHERE student_id = ? AND status = 'saved'", (student_id,))
    completed_courses = [row[0] for row in course_rows]
    messages = db.fetchall("SELECT sender, text FROM messages WHERE student_id = ? ORDER BY sent_at DESC LIMIT 5", (student_id,))
    chat_history = [{"sender": msg[0], "text": msg[1]} for msg in messages[::-1]]
    bot_reply = get_smart_dulms_answer(message=user_message, completed_courses=completed_courses, chat_history=chat_history)
    return jsonify({"response": bot_reply})

@app.route("/calculate_gpa", methods=["POST"])
def calculate_gpa_api():
    data = request.get_json()
    return jsonify(calculate_gpa(data.get("courses", [])))

@app.route("/message", methods=["POST"])
def save_message():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    if is_parent(): return jsonify({"error": "Parents do not have access to chat"}), 403
    data = request.get_json()
    sender = data.get("sender")
    text = data.get("text")
    if not sender or not text: return jsonify({"error": "Missing data"}), 400
    student_id = session['student_id']
    db.execute("INSERT INTO messages (student_id, sender, text, sent_at) VALUES (?, ?, ?, ?)", (student_id, sender, text, datetime.now()))
    response = get_dulms_answer(text)
    if response == "Sorry, I couldn't find information related to that in the DULMS system.":
        response = "I'm not sure about that, please ask about DULMS, GPA, or registration."
    db.execute("INSERT INTO messages (student_id, sender, text, sent_at) VALUES (?, ?, ?, ?)", (student_id, "bot", response, datetime.now()))
    return jsonify({"status": "saved", "bot_reply": response}), 200

@app.route("/messages/<student_id>", methods=["GET"])
def get_messages(student_id):
    msgs = db.fetchall("SELECT sender, text, sent_at FROM messages WHERE student_id = ? ORDER BY sent_at ASC", (student_id,))
    return jsonify(msgs)

@app.route('/save-schedule', methods=['POST'])
def save_schedule():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    if is_parent(): return jsonify({"error": "Parents cannot edit schedule"}), 403
    data = request.get_json()
    entries = data.get('schedule', [])
    student_id = session['student_id']
    db.execute("DELETE FROM schedule WHERE student_id = ?", (student_id,))
    for entry in entries:
        db.execute("INSERT INTO schedule (student_id, course_name, day, time, room) VALUES (?, ?, ?, ?, ?)",
                   (student_id, entry['course_name'], entry['day'], entry['time'], entry.get('room', '')))
    return jsonify({"status": "success", "message": "Schedule saved!"}), 200

@app.route('/load-schedule', methods=['GET'])
def load_schedule():
    if 'student_id' not in session: return jsonify({"error": "Not logged in"}), 401
    student_id = session['student_id']
    rows = db.fetchall("SELECT course_name, day, time, room FROM schedule WHERE student_id = ?", (student_id,))
    return jsonify([{"course_name": r[0], "day": r[1], "time": r[2], "room": r[3]} for r in rows]), 200

@app.route("/all-courses", methods=["GET"])
def all_courses():
    return jsonify(get_all_courses(root))

@app.route('/<path:filename>')
def serve_static(filename):
    if filename.startswith('static/'): return send_from_directory('.', filename)
    elif os.path.exists(os.path.join('templates', filename)): return send_from_directory('templates', filename)
    else: return send_from_directory('static', 'index.html')

if __name__ == "__main__":
    print("Server running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)