from pydantic import BaseModel, EmailStr, field_validator
from datetime import datetime
from typing import Optional


# --- Request Schemas ---

class UserRegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

    @field_validator('password')
    @classmethod
    def password_length(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        if len(v) > 64:
            raise ValueError('Password must be 64 characters or fewer')
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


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
