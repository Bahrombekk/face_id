from pydantic import BaseModel, Field
from typing import Any, Optional
import uuid
from datetime import datetime

_IMG_EXAMPLE = "data:image/jpeg;base64,/9j/4AAQSkZJRgAB..."
_IMG_DESC = "Rasm: base64 string (data:image/jpeg;base64,...) yoki https:// URL"


# ─── Enroll ──────────────────────────────────────────────────

class EnrollRequest(BaseModel):
    image: str = Field(..., description=_IMG_DESC, example=_IMG_EXAMPLE)
    person_id: str = Field(..., description="Tashqi ID (hodim raqami, UUID va h.k.)", example="EMP-001")
    metadata: dict[str, Any] = Field(
        default={},
        description="Ixtiyoriy qo'shimcha ma'lumotlar",
        example={"name": "Ali Valiyev", "department": "IT", "position": "Dasturchi"},
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "image": _IMG_EXAMPLE,
                "person_id": "EMP-001",
                "metadata": {"name": "Ali Valiyev", "department": "IT"},
            }
        }
    }


class EnrollResponse(BaseModel):
    success: bool
    person_id: str
    quality: float = Field(..., description="Yuz sifati koeffitsienti (0.0 – 1.0)")
    message: str


# ─── Batch Enroll ─────────────────────────────────────────────

class BatchEnrollItem(BaseModel):
    person_id: str = Field(..., example="EMP-002")
    image: str = Field(..., description=_IMG_DESC, example=_IMG_EXAMPLE)
    metadata: dict[str, Any] = Field(default={}, example={"name": "Sardor Toshmatov"})


class BatchEnrollRequest(BaseModel):
    items: list[BatchEnrollItem] = Field(
        ...,
        description="Ro'yxatdan o'tkaziladigan shaxslar ro'yxati (maks 100 ta)",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "items": [
                    {"person_id": "EMP-001", "image": _IMG_EXAMPLE, "metadata": {"name": "Ali Valiyev"}},
                    {"person_id": "EMP-002", "image": _IMG_EXAMPLE, "metadata": {"name": "Sardor Toshmatov"}},
                ]
            }
        }
    }


class BatchEnrollResponse(BaseModel):
    total: int = Field(..., description="Jami yuborilgan shaxslar soni")
    enrolled: int = Field(..., description="Muvaffaqiyatli ro'yxatdan o'tkazilganlar soni")
    success: list[dict[str, Any]]
    failed: list[dict[str, Any]]


# ─── Verify (1:1) ─────────────────────────────────────────────

class VerifyRequest(BaseModel):
    image: str = Field(..., description=_IMG_DESC, example=_IMG_EXAMPLE)
    person_id: str = Field(..., description="Tekshiriladigan shaxs ID si", example="EMP-001")

    model_config = {
        "json_schema_extra": {
            "example": {
                "image": _IMG_EXAMPLE,
                "person_id": "EMP-001",
            }
        }
    }


class VerifyResponse(BaseModel):
    match: bool = Field(..., description="Yuz mos kelsa `true`")
    confidence: float = Field(..., description="O'xshashlik koeffitsienti (0.0 – 1.0)", example=0.8732)
    person_id: str
    threshold: float = Field(..., description="Tashkilot sozlamalaridagi chegara qiymati", example=0.45)
    liveness_score: Optional[float] = Field(None, description="Anti-spoofing balli (null = tekshirilmagan)")


# ─── Liveness check (bir kadr, WS'siz) ────────────────────────

class LivenessCheckRequest(BaseModel):
    image: str = Field(..., description=_IMG_DESC, example=_IMG_EXAMPLE)

    model_config = {
        "json_schema_extra": {
            "example": {
                "image": _IMG_EXAMPLE,
            }
        }
    }


class LivenessCheckResponse(BaseModel):
    live: bool = Field(..., description="Jonli yuz deb topilsa `true`")
    score: float = Field(..., description="Anti-spoof balli (0.0 – 1.0, 1 → jonli)", example=0.9873)
    threshold: float = Field(..., description="Sozlamadagi spoof chegarasi", example=0.5)
    engine: str = Field(..., description="Ishlatilgan engine: flip | ensemble | ensemble(fallback) | both", example="flip")
    status: str = Field(..., description="ok | too_far | too_close", example="ok")
    phone: bool = Field(False, description="Yuz telefon/ekran ichida aniqlandi")
    screen: bool = Field(False, description="Ekran letterbox (qora hoshiya) signali")
    det: Optional[dict] = Field(None, description="Per-model ballar (debug)")
    snapshot_id: Optional[str] = Field(
        None,
        description="Saqlangan kadr ID si — rasm `GET /compare/snapshot/{id}` orqali olinadi. "
                    "Spoof'da har doim, live'da save_snapshots yoqiq bo'lsa to'ldiriladi.",
    )


# ─── Identify (1:N) ───────────────────────────────────────────

class IdentifyRequest(BaseModel):
    image: str = Field(..., description=_IMG_DESC, example=_IMG_EXAMPLE)
    top_k: int = Field(1, ge=1, le=10, description="Qaytariladigan eng mos natijalar soni (1–10)", example=1)
    dept_slug: Optional[str] = Field(
        None,
        description="Faqat shu bo'lim ichida qidirish (ixtiyoriy)",
        example=None,
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "image": _IMG_EXAMPLE,
                "top_k": 1,
                "dept_slug": None,
            }
        }
    }


class IdentifyMatch(BaseModel):
    person_id: str
    confidence: float = Field(..., description="O'xshashlik balli", example=0.9241)
    metadata: dict[str, Any]


class IdentifyResponse(BaseModel):
    found: bool = Field(..., description="Threshold dan yuqori mos keluvchi topildimi")
    matches: list[IdentifyMatch]
    face_detected: bool = Field(..., description="Rasmda yuz aniqlandi mi")
    liveness_score: Optional[float] = Field(None, description="Anti-spoofing balli")


# ─── Person ───────────────────────────────────────────────────

class PersonOut(BaseModel):
    id: uuid.UUID
    external_id: str
    metadata: dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True
