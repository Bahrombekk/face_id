import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.auth import router as auth_router
from app.db.database import engine, Base
from app.config import settings
import app.models.admin  # noqa: register models

_docs_url = "/docs" if os.getenv("ENVIRONMENT", "development") != "production" else None

app = FastAPI(title="Auth Service", version="1.0.0", docs_url=_docs_url)

_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
# Cookie'li (credentials) so'rovlarni faqat ANIQ origin'lar bilan qo'shamiz.
# "*" + credentials xavfli (har qanday sayt cookie bilan chaqira oladi) — bu
# holda credentials o'chiriladi.
_wildcard = "*" in _cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=not _wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _bootstrap_admin()


async def _bootstrap_admin():
    """Hech qanday admin bo'lmasa va ADMIN_PASSWORD berilgan bo'lsa, boshlang'ich
    adminni yaratadi. Parol env'dan olinadi — kodda/DB seed'da saqlanmaydi."""
    if not settings.ADMIN_PASSWORD:
        return
    from sqlalchemy import text
    from app.db.database import AsyncSessionLocal
    from app.core.security import hash_password
    try:
        async with AsyncSessionLocal() as db:
            existing = (await db.execute(text("SELECT COUNT(*) FROM admins"))).scalar()
            if existing and existing > 0:
                return
            await db.execute(
                text("""INSERT INTO admins (username, email, password_hash, role)
                        VALUES (:u, :e, :p, 'admin')
                        ON CONFLICT DO NOTHING"""),
                {"u": settings.ADMIN_USERNAME, "e": settings.ADMIN_EMAIL,
                 "p": hash_password(settings.ADMIN_PASSWORD)},
            )
            await db.commit()
            print(f"[bootstrap] boshlang'ich admin yaratildi: {settings.ADMIN_USERNAME}")
    except Exception as e:
        print(f"[bootstrap] admin yaratib bo'lmadi: {e}")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "auth"}
