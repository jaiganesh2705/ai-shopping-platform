import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_EMAIL = os.getenv("FROM_EMAIL")


def send_otp_email(to_email: str, otp: str):
    # Check if SMTP configuration is set
    if not SMTP_HOST:
        # Development fallback: use mock email when not configured
        print(f"[MOCK EMAIL] OTP for {to_email}: {otp}")
        return
    
    if not SMTP_USER or not SMTP_PASSWORD:
        raise RuntimeError(
            "SMTP_USER or SMTP_PASSWORD not configured. Please set these in .env file. "
            "For Gmail: use your email and an app-specific password from myaccount.google.com/apppasswords"
        )
    if not FROM_EMAIL:
        raise RuntimeError(
            "FROM_EMAIL not configured. Please set FROM_EMAIL in .env file"
        )
    
    subject = "Your verification code"
    body = f"Your verification code is: {otp}\nThis code will expire in 5 minutes."

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
            print(f"[EMAIL SENT] OTP sent to {to_email}")
    except smtplib.SMTPAuthenticationError as e:
        raise RuntimeError(f"SMTP Authentication failed. Check SMTP_USER and SMTP_PASSWORD: {str(e)}")
    except smtplib.SMTPException as e:
        raise RuntimeError(f"SMTP error: {str(e)}")
    except Exception as e:
        raise RuntimeError(f"Failed to send email: {str(e)}")