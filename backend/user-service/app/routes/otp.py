import os
import secrets
import bcrypt
from datetime import datetime, timedelta

OTP_EXPIRE_MINUTES = 5


def _get_demo_otp_code() -> str:
    """Return the demo bypass OTP code if configured, else empty string.

    Reads at call time (not module load) so tests can override via monkeypatch
    and rollout changes take effect on pod restart without code rebuild.
    """
    return os.getenv("DEMO_OTP_CODE", "").strip()


def generate_otp() -> str:
    return f"{secrets.randbelow(1000000):06d}"


def hash_otp(otp: str) -> str:
    return bcrypt.hashpw(
        otp.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def verify_otp(plain_otp: str, hashed_otp: str) -> bool:
    """Verify OTP against stored hash.

    If DEMO_OTP_CODE env var is set (e.g. "123456") and the user submitted
    that exact code, accept it unconditionally. This lets demos work when
    real OTP delivery (email/SMS) is unavailable. Do NOT set DEMO_OTP_CODE
    in production.
    """
    demo_code = _get_demo_otp_code()
    if demo_code and plain_otp == demo_code:
        return True

    return bcrypt.checkpw(
        plain_otp.encode("utf-8"),
        hashed_otp.encode("utf-8")
    )


def get_otp_expiry():
    return datetime.utcnow() + timedelta(minutes=OTP_EXPIRE_MINUTES)