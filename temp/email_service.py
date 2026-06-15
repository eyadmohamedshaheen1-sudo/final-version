import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ========== إعدادات Gmail ==========
SENDER_EMAIL = "deltauni.academic.guide@gmail.com"
SENDER_PASSWORD = "ffxl bpud sluo rpcs"
# ====================================

def send_warning_email(student_email: str, student_id: str, gpa: float, warnings_count: int, semester_key: str = None):
    """
    بيبعت إيميل تحذير للطالب لما الـ SGPA يقل عن 2.
    semester_key = مثلاً "L1S1" أو "L2S2"
    """
    remaining = 5 - warnings_count

    # تحويل الـ key لشكل مقروء
    if semester_key:
        try:
            # L1S1 → Level 1 - Semester 1
            parts = semester_key.replace('L', '').split('S')
            level_num = parts[0]
            sem_num = parts[1]
            sem_label = f"Level {level_num} - Semester {sem_num}"
        except:
            sem_label = semester_key
    else:
        sem_label = "Current Semester"

    subject = f"⚠️ Academic Warning - Semester GPA Below Minimum | Student {student_id}"

    if remaining > 0:
        warning_body = f"""
        <p>Your <strong>Semester GPA (SGPA)</strong> for <strong style="color:#2c5aa0;">{sem_label}</strong> 
        is <strong style="color:#e53e3e;">{gpa:.2f}</strong>, 
        which is below the minimum required SGPA of <strong>2.00</strong>.</p>

        <p>This is warning <strong>{warnings_count} of 5</strong>. 
        You have <strong>{remaining} warning(s) remaining</strong> before academic dismissal.</p>

        <p>Please contact your academic advisor immediately to discuss an improvement plan.</p>
        """
    else:
        warning_body = f"""
        <p>Your <strong>Semester GPA (SGPA)</strong> for <strong style="color:#2c5aa0;">{sem_label}</strong> 
        is <strong style="color:#e53e3e;">{gpa:.2f}</strong>, 
        which is critically below the minimum required SGPA of <strong>2.00</strong>.</p>

        <p style="color:#c53030; font-weight:bold;">
        ⚠️ This is your FINAL warning (5/5). 
        Continued failure to meet the minimum SGPA requirement will result in academic dismissal.
        </p>

        <p>You must meet with your academic advisor immediately.</p>
        """

    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; background-color: #f7fafc; padding: 30px;">
        <div style="max-width: 600px; margin: auto; background: white; border-radius: 10px;
                    box-shadow: 0 2px 10px rgba(0,0,0,0.1); overflow: hidden;">

            <!-- Header -->
            <div style="background: #0d2a4d; padding: 20px 30px; text-align: center;">
                <h2 style="color: white; margin: 0;">Delta University</h2>
                <p style="color: #90cdf4; margin: 5px 0 0;">Academic Affairs Office</p>
            </div>

            <!-- Body -->
            <div style="padding: 30px;">
                <h3 style="color: #c53030;">Academic Warning Notice</h3>
                <p>Dear Student <strong>{student_id}</strong>,</p>

                {warning_body}

                <!-- Semester Info Box -->
                <div style="background: #f0f9ff; border-left: 4px solid #2c5aa0; padding: 12px; border-radius: 6px; margin: 20px 0;">
                    <p style="margin:0; font-weight:600; color:#0d2a4d;">📊 Affected Semester:</p>
                    <p style="margin:6px 0 0; color:#2c5aa0; font-size:18px; font-weight:700;">{sem_label}</p>
                    <p style="margin:4px 0 0; color:#e53e3e; font-weight:600;">SGPA: {gpa:.2f}</p>
                </div>

                <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;">
                <p style="color: #718096; font-size: 13px;">
                    This is an automated message from the Delta University Academic Guide System.<br>
                    Please do not reply to this email.
                </p>
            </div>

            <!-- Footer -->
            <div style="background: #f0f4f8; padding: 15px 30px; text-align: center;">
                <p style="color: #a0aec0; font-size: 12px; margin: 0;">
                    © 2025 Delta University — Academic Guide
                </p>
            </div>
        </div>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SENDER_EMAIL
    msg["To"] = student_email
    msg.attach(MIMEText(html_content, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, student_email, msg.as_string())
        print(f"[EMAIL] Warning sent to {student_email} (warning {warnings_count}/5) - {sem_label}")
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] Failed to send to {student_email}: {e}")
        return False