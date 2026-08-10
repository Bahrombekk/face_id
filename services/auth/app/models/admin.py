import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base


class Admin(Base):
    __tablename__ = "admins"
    __table_args__ = {"extend_existing": True}

    id:            Mapped[uuid.UUID]        = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username:      Mapped[str]              = mapped_column(String(100), unique=True, nullable=False)
    email:         Mapped[str]              = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str]              = mapped_column(String(255), nullable=False)
    role:          Mapped[str]              = mapped_column(String(20), default="admin")
    face_enrolled: Mapped[bool]             = mapped_column(Boolean, default=False)
    is_active:     Mapped[bool]             = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None]  = mapped_column(DateTime(timezone=True), nullable=True)
    created_at:    Mapped[datetime]         = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
