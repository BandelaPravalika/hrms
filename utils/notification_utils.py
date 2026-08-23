import smtplib
import os
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from models import db
from models.notification import Notification

def create_notification(user_id=None, role=None, message=""):
    """
    Creates an in-app notification record in the database.
    Can be targeted to a specific user_id or a broader role.
    """
    try:
        notif = Notification(
            user_id=user_id,
            role=role,
            message=message,
            created_at=datetime.utcnow(),
            is_read=False
        )
        db.session.add(notif)
        db.session.flush() # Flush to ensure it's part of the transaction
        return True
    except Exception as e:
        print(f"Error creating notification: {e}")
        return False

def send_async_email(msg):
    """Sends email in a separate thread to avoid blocking the main application."""
    # Use environment variables for credentials, fallback to hardcoded for dev if needed
    sender_email = os.getenv("MAIL_USERNAME", "tulasiseelam9@gmail.com")
    password = os.getenv("MAIL_PASSWORD")

    if not password:
        print("[WARNING] MAIL_PASSWORD not set. Skipping login notification email.")
        return

    try:
        # Connect to Gmail SMTP server
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, password)
        server.send_message(msg)
        server.quit()
        print(f"[SUCCESS] Email sent to {msg['To']}")
    except Exception as e:
        print(f"[ERROR] Error sending email: {e}")

def send_security_alert_email(to_email, login_time):
    """Sends a security alert email about a new login."""
    subject = "Security Alert: New Login Detected"
    
    body = f"""
    <html>
    <body>
        <h3>New Login Detected</h3>
        <p>Hello,</p>
        <p>We detected a new login to your HRMS account.</p>
        <ul>
            <li><strong>Time:</strong> {login_time}</li>
        </ul>
        <p>If this was you, you can ignore this email.</p>
        <p>If you did not log in, please contact support immediately.</p>
        <br>
        <p>Regards,<br>HRMS Team</p>
    </body>
    </html>
    """

    msg = MIMEMultipart()
    msg["From"] = os.getenv("MAIL_USERNAME", "HRMS Security")
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "html"))

    # Run in separate thread
    thread = threading.Thread(target=send_async_email, args=(msg,))
    thread.start()

def send_login_success_email(to_email, login_time):
    """Sends a confirmation email for successful login."""
    subject = "Login Successful"
    
    body = f"""
    <html>
    <body>
        <h3>Login Successful</h3>
        <p>Hello,</p>
        <p>You have logged in successfully to your HRMS account.</p>
        <p><strong>Date & Time:</strong> {login_time}</p>
        <p>Welcome! You can now access your dashboard.</p>
        <br>
        <p>Regards,<br>HRMS Team</p>
    </body>
    </html>
    """

    msg = MIMEMultipart()
    msg["From"] = os.getenv("MAIL_USERNAME", "HRMS Team")
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "html"))

    # Run in separate thread
    thread = threading.Thread(target=send_async_email, args=(msg,))
    thread.start()

def send_password_reset_otp(to_email, otp):
    """Sends an OTP for password reset."""
    subject = "Password Reset OTP"
    
    body = f"""
    <html>
    <body>
        <h3>Password Reset Request</h3>
        <p>Hello,</p>
        <p>You requested to reset your password. Please use the OTP below to proceed:</p>
        <h2 style="color: #2c3e50; letter-spacing: 2px;">{otp}</h2>
        <p>This OTP is valid for 10 minutes.</p>
        <p>If you did not request a password reset, please ignore this email.</p>
        <br>
        <p>Regards,<br>HRMS Team</p>
    </body>
    </html>
    """

    msg = MIMEMultipart()
    msg["From"] = os.getenv("MAIL_USERNAME", "HRMS Security")
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "html"))

    # Run in separate thread
    thread = threading.Thread(target=send_async_email, args=(msg,))
    thread.start()