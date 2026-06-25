import secrets
import bcrypt
from datetime import datetime, timedelta

OTP_EXPIRE_MINUTES = 5


def generate_otp() -> str:
    return f"{secrets.randbelow(1000000):06d}"


def hash_otp(otp: str) -> str:
    return bcrypt.hashpw(
        otp.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def verify_otp(plain_otp: str, hashed_otp: str) -> bool:
    return bcrypt.checkpw(
        plain_otp.encode("utf-8"),
        hashed_otp.encode("utf-8")
    )


def get_otp_expiry():
    return datetime.utcnow() + timedelta(minutes=OTP_EXPIRE_MINUTES)