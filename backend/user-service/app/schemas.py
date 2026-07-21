from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from datetime import datetime
from typing import Optional


# --- Request Schemas ---


class UserRegisterRequest(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    password: str
    verification_code: str

    @model_validator(mode="after")
    def email_or_phone_required(self):
        if not self.email and not self.phone:
            raise ValueError("Email or phone is required")
        return self

    @field_validator("password")
    @classmethod
    def password_length(cls, v):
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        if len(v) > 64:
            raise ValueError("Password must be 64 characters or fewer")
        return v


class UserLoginRequest(BaseModel):
    identifier: str
    password: str


class UserOtpLoginRequest(BaseModel):
    identifier: str
    verification_code: str


class ResetPasswordRequest(BaseModel):
    identifier: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_length(cls, v):
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        if len(v) > 64:
            raise ValueError("Password must be 64 characters or fewer")
        return v


# --- Response Schemas ---

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    message: str
    version: str = "v1"

class SendOtpRequest(BaseModel):
    identifier: str


class ThemePreferenceUpdateRequest(BaseModel):
    theme_id: str
    ai_theme_name: Optional[str] = ""
    ai_theme_vars: dict = Field(default_factory=dict)


class ThemePreferenceResponse(BaseModel):
    theme_id: str = "classic"
    ai_theme_name: str = ""
    ai_theme_vars: dict = Field(default_factory=dict)
