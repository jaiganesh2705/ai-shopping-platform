from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from sqlalchemy import or_
from datetime import datetime, timedelta
import os
import json
import re

from app.database import get_db
from app.models import User, UserOtp, UserPreference
from app.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    UserOtpLoginRequest,
    ResetPasswordRequest,
    SendOtpRequest,
    TokenResponse,
    MessageResponse,
    ThemePreferenceResponse,
    ThemePreferenceUpdateRequest,
)
from app.auth import hash_password, verify_password, create_access_token, decode_access_token
from app.routes.otp import generate_otp, hash_otp, verify_otp, get_otp_expiry
from app.routes.email_service import send_otp_email
from app.routes.sms_service import send_otp_sms


# API versioned router — all routes are under /api/v1/users
router = APIRouter(prefix="/api/v1/users", tags=["Users v1"])
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_IDEMPOTENT_GRACE_SECONDS = 120
auth_scheme = HTTPBearer(auto_error=False)


def _is_email(identifier: str) -> bool:
    return "@" in identifier


def _is_phone(identifier: str) -> bool:
    # E.164 format, for example: +819012345678
    return re.fullmatch(r"\+[1-9]\d{7,14}", identifier) is not None


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is not None:
        return expires_at <= datetime.now(expires_at.tzinfo)
    return expires_at <= datetime.utcnow()


def _is_within_cooldown(created_at: datetime) -> bool:
    if created_at.tzinfo is not None:
        now = datetime.now(created_at.tzinfo)
    else:
        now = datetime.utcnow()
    return (now - created_at) < timedelta(seconds=OTP_RESEND_COOLDOWN_SECONDS)


def _is_within_grace(created_at: datetime, seconds: int) -> bool:
    if created_at.tzinfo is not None:
        now = datetime.now(created_at.tzinfo)
    else:
        now = datetime.utcnow()
    return (now - created_at) <= timedelta(seconds=seconds)


def _get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(auth_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


@router.post("/check")
def check_user_exists(payload: dict, db: Session = Depends(get_db)):
    identifier = payload.get("identifier")

    if not identifier:
        raise HTTPException(
            status_code=400,
            detail="Identifier is required"
        )

    if not _is_email(identifier) and not _is_phone(identifier):
        raise HTTPException(
            status_code=400,
            detail="Identifier must be a valid email or E.164 phone number"
        )

    identifier = identifier.strip()

    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    return {
        "exists": user is not None
    }


@router.post("/send-otp", response_model=MessageResponse)
def send_otp(payload: SendOtpRequest, db: Session = Depends(get_db)):
    """
    Unified OTP endpoint for both registration and login.
    - If user exists → creates OTP with purpose="login"
    - If user doesn't exist → creates OTP with purpose="register"
    """
    identifier = payload.identifier.strip()

    if not identifier:
        raise HTTPException(
            status_code=400,
            detail="Identifier is required"
        )

    if not _is_email(identifier) and not _is_phone(identifier):
        raise HTTPException(
            status_code=400,
            detail="Identifier must be a valid email or E.164 phone number"
        )

    # Check if user exists to determine purpose
    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    purpose = "login" if user else "register"

    # Check for existing valid OTP to avoid spam
    latest_otp = db.query(UserOtp).filter(
        UserOtp.identifier == identifier,
        UserOtp.purpose == purpose,
        UserOtp.is_used.is_(False)
    ).order_by(UserOtp.created_at.desc()).first()

    if latest_otp and not _is_expired(latest_otp.expires_at) and _is_within_cooldown(latest_otp.created_at):
        print(f"[OTP COOLDOWN] identifier={identifier}, purpose={purpose}, cooldown in effect")
        return {
            "message": "Verification code already sent. Please check your inbox",
            "version": "v1"
        }

    otp = generate_otp()

    otp_record = UserOtp(
        identifier=identifier,
        otp_hash=hash_otp(otp),
        purpose=purpose,
        expires_at=get_otp_expiry(),
        is_used=False,
        attempts=0,
    )

    db.add(otp_record)
    db.commit()
    print(f"[OTP CREATED] identifier={identifier}, purpose={purpose}, otp={otp}, db_id={otp_record.id}")

    demo_bypass_enabled = bool(os.getenv("DEMO_OTP_CODE", "").strip())

    try:
        if _is_email(identifier):
            send_otp_email(identifier, otp)
        else:
            send_otp_sms(identifier, otp)
    except Exception as exc:
        if demo_bypass_enabled:
            # Demo mode: email/SMS delivery is unavailable, but we keep the
            # OTP record so the demo bypass code (DEMO_OTP_CODE) can still be
            # used to complete the flow.
            print(f"[OTP DELIVERY SKIPPED - DEMO] identifier={identifier}, error={exc}")
            return {
                "message": "Verification code sent",
                "version": "v1"
            }

        db.delete(otp_record)
        db.commit()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send verification code: {exc}"
        ) from exc

    return {
        "message": "Verification code sent",
        "version": "v1"
    }


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip() if payload.email else None
    phone = payload.phone.strip() if payload.phone else None

    if not email and not phone:
        raise HTTPException(
            status_code=400,
            detail="Email or phone is required"
        )

    filters = []

    if email:
        filters.append(User.email == email)

    if phone:
        filters.append(User.phone == phone)

    existing = db.query(User).filter(or_(*filters)).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email or phone already registered"
        )

    identifier = email or phone
    verification_code = payload.verification_code.strip()

    print(f"[REGISTER] identifier={identifier}, code={verification_code}")

    # Look for OTP with purpose="register" first, then fall back to any other non-used OTP
    otp_record = db.query(UserOtp).filter(
        UserOtp.identifier == identifier,
        UserOtp.purpose == "register",
        UserOtp.is_used.is_(False)
    ).order_by(UserOtp.created_at.desc()).first()

    if not otp_record:
        # Fallback: accept any non-used OTP for this identifier
        otp_record = db.query(UserOtp).filter(
            UserOtp.identifier == identifier,
            UserOtp.is_used.is_(False)
        ).order_by(UserOtp.created_at.desc()).first()

    if not otp_record:
        raise HTTPException(
            status_code=400,
            detail="Verification code not found. Please request a new code"
        )

    if _is_expired(otp_record.expires_at):
        raise HTTPException(
            status_code=400,
            detail="Verification code has expired"
        )

    if not verify_otp(verification_code, otp_record.otp_hash):
        otp_record.attempts += 1
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Invalid verification code"
        )

    otp_record.is_used = True

    user = User(
        name=payload.name,
        email=email,
        phone=phone,
        password=hash_password(payload.password),
        is_verified=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "User registered successfully",
        "version": "v1"
    }


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()

    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid email, phone or password"
        )

    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "phone": user.phone,
    })

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.post("/send-login-otp", response_model=MessageResponse)
def send_login_otp(payload: SendOtpRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()

    if not identifier:
        raise HTTPException(
            status_code=400,
            detail="Identifier is required"
        )

    if not _is_email(identifier) and not _is_phone(identifier):
        raise HTTPException(
            status_code=400,
            detail="Identifier must be a valid email or E.164 phone number"
        )

    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    otp = generate_otp()

    otp_record = UserOtp(
        identifier=identifier,
        otp_hash=hash_otp(otp),
        purpose="login",
        expires_at=get_otp_expiry(),
        is_used=False,
        attempts=0,
    )

    db.add(otp_record)
    db.commit()
    print(f"[OTP CREATED] identifier={identifier}, purpose=login, otp={otp}, db_id={otp_record.id}")

    try:
        if _is_email(identifier):
            send_otp_email(identifier, otp)
        else:
            send_otp_sms(identifier, otp)
    except Exception as exc:
        db.delete(otp_record)
        db.commit()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send verification code: {exc}"
        ) from exc

    return {
        "message": "Verification code sent",
        "version": "v1"
    }


@router.post("/login-otp", response_model=TokenResponse)
def login_with_otp(payload: UserOtpLoginRequest, db: Session = Depends(get_db)):
    """
    OTP-based login - accepts OTPs with purpose="login"
    """
    identifier = payload.identifier.strip()
    verification_code = payload.verification_code.strip()

    if not identifier:
        raise HTTPException(
            status_code=400,
            detail="Identifier is required"
        )

    if not verification_code:
        raise HTTPException(
            status_code=400,
            detail="Verification code is required"
        )

    print(f"[OTP LOGIN] identifier={identifier}, code={verification_code}")

    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid identifier or verification code"
        )

    # Look for OTP with purpose="login" first, then fall back to any other non-used OTP
    otp_record = db.query(UserOtp).filter(
        UserOtp.identifier == identifier,
        UserOtp.purpose == "login",
        UserOtp.is_used.is_(False)
    ).order_by(UserOtp.created_at.desc()).first()

    if not otp_record:
        # Fallback: accept any non-used OTP for this identifier
        otp_record = db.query(UserOtp).filter(
            UserOtp.identifier == identifier,
            UserOtp.is_used.is_(False)
        ).order_by(UserOtp.created_at.desc()).first()

    print(f"[OTP LOOKUP] identifier={identifier}, found={otp_record is not None}")
    if otp_record:
        print(f"[OTP DETAILS] purpose={otp_record.purpose}, expires_at={otp_record.expires_at}, is_used={otp_record.is_used}")

    if not otp_record:
        # Idempotent fallback for fast double-submit UX: allow latest used OTP briefly
        # if the provided code still matches and the OTP is not expired.
        recently_used = db.query(UserOtp).filter(
            UserOtp.identifier == identifier,
            UserOtp.purpose == "login",
            UserOtp.is_used.is_(True)
        ).order_by(UserOtp.created_at.desc()).first()

        if (
            recently_used
            and not _is_expired(recently_used.expires_at)
            and _is_within_grace(recently_used.created_at, OTP_IDEMPOTENT_GRACE_SECONDS)
            and verify_otp(verification_code, recently_used.otp_hash)
        ):
            print(
                f"[OTP IDEMPOTENT LOGIN] identifier={identifier}, otp_id={recently_used.id}, "
                f"grace={OTP_IDEMPOTENT_GRACE_SECONDS}s"
            )
            otp_record = recently_used

    if not otp_record:
        raise HTTPException(
            status_code=400,
            detail="Verification code not found. Please request a new code"
        )

    if _is_expired(otp_record.expires_at):
        raise HTTPException(
            status_code=400,
            detail="Verification code has expired"
        )

    if not verify_otp(verification_code, otp_record.otp_hash):
        otp_record.attempts += 1
        db.commit()
        raise HTTPException(
            status_code=401,
            detail="Invalid identifier or verification code"
        )

    if not otp_record.is_used:
        otp_record.is_used = True

    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "phone": user.phone,
    })

    db.commit()

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()

    if not identifier:
        raise HTTPException(status_code=400, detail="Identifier is required")

    if not _is_email(identifier) and not _is_phone(identifier):
        raise HTTPException(
            status_code=400,
            detail="Identifier must be a valid email or E.164 phone number"
        )

    user = db.query(User).filter(
        or_(
            User.email == identifier,
            User.phone == identifier
        )
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.password = hash_password(payload.new_password)
    db.commit()

    return {
        "message": "Password reset successfully",
        "version": "v1"
    }


@router.get("/health", response_model=MessageResponse)
def health():
    return {
        "message": "user-service is running",
        "version": "v1"
    }


@router.get("/theme", response_model=ThemePreferenceResponse)
def get_theme_preference(
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(UserPreference.user_id == current_user.id).first()
    if not pref:
        return ThemePreferenceResponse(theme_id="classic", ai_theme_name="", ai_theme_vars={})

    try:
        ai_vars = json.loads(pref.ai_theme_vars_json) if pref.ai_theme_vars_json else {}
    except Exception:
        ai_vars = {}

    return ThemePreferenceResponse(
        theme_id=pref.theme_id or "classic",
        ai_theme_name=pref.ai_theme_name or "",
        ai_theme_vars=ai_vars if isinstance(ai_vars, dict) else {},
    )


@router.put("/theme", response_model=ThemePreferenceResponse)
def update_theme_preference(
    payload: ThemePreferenceUpdateRequest,
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(UserPreference.user_id == current_user.id).first()
    if not pref:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)

    pref.theme_id = (payload.theme_id or "classic").strip() or "classic"
    pref.ai_theme_name = (payload.ai_theme_name or "").strip()[:120] if payload.ai_theme_name else ""
    pref.ai_theme_vars_json = json.dumps(payload.ai_theme_vars or {})
    db.commit()

    return ThemePreferenceResponse(
        theme_id=pref.theme_id,
        ai_theme_name=pref.ai_theme_name or "",
        ai_theme_vars=payload.ai_theme_vars or {},
    )