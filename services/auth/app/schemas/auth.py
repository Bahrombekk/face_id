from pydantic import BaseModel, EmailStr
from typing import Optional
import uuid
from datetime import datetime


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    username: str


class RefreshRequest(BaseModel):
    refresh_token: str


# ─── Admin yaratish ──────────────────────────────────────────

class AdminCreate(BaseModel):
    username: str
    email: EmailStr
    password: str
    role: str = "admin"


class AdminOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    role: str
    face_enrolled: bool
    is_active: bool
    last_login_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str
