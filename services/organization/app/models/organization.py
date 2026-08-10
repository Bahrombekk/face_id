from datetime import datetime
from sqlalchemy import String, Integer, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base


class Settings(Base):
    __tablename__ = "settings"

    id:         Mapped[int]      = mapped_column(Integer, primary_key=True, default=1)
    name:       Mapped[str]      = mapped_column(String(255), default="NDT")
    settings:   Mapped[dict]     = mapped_column(JSONB, default=lambda: {
        "mode": "1:N",
        "anti_spoofing": False,
        "threshold": 0.45,
        "recognition_model": "ArcFace",
        "detection_model": "RetinaFace",
        "embedding_dim": 512,
        "webhook_url": None,
        "allowed_ips": [],
        "adaptive_learning": False,
        "adaptive_weight": 0.3,
    })
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
