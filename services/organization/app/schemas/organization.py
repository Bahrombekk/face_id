import re
from pydantic import BaseModel, field_validator
from typing import Any, Optional
from datetime import datetime

SLUG_REGEX = re.compile(r'^[a-z0-9][a-z0-9-]{0,99}$')


# ─── Settings ────────────────────────────────────────────────

class SettingsUpdate(BaseModel):
    name:               Optional[str]   = None
    mode:               Optional[str]   = None
    anti_spoofing:      Optional[bool]  = None
    threshold:          Optional[float] = None
    recognition_model:  Optional[str]   = None
    detection_model:    Optional[str]   = None
    embedding_dim:      Optional[int]   = None
    webhook_url:        Optional[str]   = None
    webhook_secret:     Optional[str]   = None
    allowed_ips:        Optional[list[str]] = None
    adaptive_learning:  Optional[bool]  = None
    adaptive_weight:    Optional[float] = None
    spoof_threshold:    Optional[float] = None
    spoof_engine:       Optional[str]   = None  # ensemble | flip | both
    motion_challenge:   Optional[bool]  = None  # yashirin harakat-buyrug'i (liveness)
    liveness_identify:  Optional[bool]  = None  # liveness'dan keyin bazadan qidirish


class SettingsOut(BaseModel):
    name:       str
    settings:   dict[str, Any]
    updated_at: datetime

    class Config:
        from_attributes = True


# ─── Divisions (Bo'limlar) ──────────────────────────────────

class DivisionCreate(BaseModel):
    name: str
    slug: str

    @field_validator('slug')
    @classmethod
    def validate_slug(cls, v: str) -> str:
        if not SLUG_REGEX.match(v):
            raise ValueError("Slug faqat kichik harf, raqam va chiziqcha (-) bo'lishi kerak (1-100 belgi)")
        return v


class DivisionMembersAdd(BaseModel):
    person_ids: list[str]


# ─── Projects ────────────────────────────────────────────────

class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectMembersAdd(BaseModel):
    person_ids: list[str]
