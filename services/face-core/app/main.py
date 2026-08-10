import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.staticfiles import StaticFiles
from app.api.face import router as face_router
from app.api.logs import router as logs_router
from app.api.employees import router as employees_router
from app.api.analyze import router as analyze_router
from app.api.session import router as session_router

logger = logging.getLogger(__name__)


async def _migrate_photos_to_files():
    """Mavjud base64 rasmlarni diskka ko'chiradi (bir martalik)."""
    import base64 as _b64, os, time as _time
    from io import BytesIO
    from PIL import Image as _Img
    from sqlalchemy import text as _text
    from app.db.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        schemas = (await db.execute(_text(
            "SELECT slug, 'org_' || replace(slug, '-', '_') AS schema FROM organizations WHERE is_active = true"
        ))).fetchall()

    for s in schemas:
        org_slug = s.slug
        schema = s.schema
        try:
            async with AsyncSessionLocal() as db:
                rows = (await db.execute(_text(f'''
                    SELECT pp.id, pp.photo_b64, p.external_id
                    FROM "{schema}".person_photos pp
                    JOIN "{schema}".persons p ON p.id = pp.person_id
                    WHERE pp.photo_b64 IS NOT NULL
                      AND pp.photo_b64 != ''
                      AND pp.photo_b64 NOT LIKE '/api/photos/%'
                '''))).fetchall()

                for row in rows:
                    try:
                        data = row.photo_b64.split(",", 1)[1] if "," in row.photo_b64 else row.photo_b64
                        img = _Img.open(BytesIO(_b64.b64decode(data))).convert("RGB")
                        img.thumbnail((512, 512), _Img.LANCZOS)
                        safe_org = org_slug.replace("-", "_")
                        safe_pid = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(row.external_id))[:64]
                        dir_path = f"/app/photos/{safe_org}/{safe_pid}"
                        os.makedirs(dir_path, exist_ok=True)
                        fname = f"{int(_time.time() * 1000)}.jpg"
                        img.save(f"{dir_path}/{fname}", "JPEG", quality=85, optimize=True)
                        url = f"/api/photos/{safe_org}/{safe_pid}/{fname}"
                        await db.execute(_text(f'UPDATE "{schema}".person_photos SET photo_b64 = :url WHERE id = CAST(:id AS uuid)'),
                                         {"url": url, "id": str(row.id)})
                    except Exception:
                        pass

                await db.commit()
                if rows:
                    logger.info(f"[migration] {schema}: {len(rows)} ta rasm faylga ko'chirildi")
        except Exception as e:
            logger.warning(f"[migration] {schema} xato: {e}")


async def _periodic_cleanup():
    """Har 24 soatda eski ma'lumotlarni o'chiradi.

    Snapshot fayllar/qatorlar — SNAPSHOT_RETENTION_DAYS (default 15 kun, disk og'ir).
    audit_logs — AUDIT_LOG_RETENTION_DAYS (default 365 kun): statistika sahifasi
    7/30/90 kunlik davrlar bilan ishlaydi, shuning uchun loglar uzoq saqlanadi.
    """
    import asyncio
    from sqlalchemy import text as _text
    from app.db.database import AsyncSessionLocal
    from app.config import settings as _settings

    snap_days = int(_settings.SNAPSHOT_RETENTION_DAYS)
    log_days = int(_settings.AUDIT_LOG_RETENTION_DAYS)

    while True:
        try:
            await asyncio.sleep(60 * 60 * 24)  # 24 soat kutish
            async with AsyncSessionLocal() as db:
                # O'chiriladigan snapshot fayllarini oldindan topamiz
                snap_rows = (await db.execute(
                    _text("SELECT ref_photo, live_photo FROM compare_snapshots "
                          "WHERE created_at < NOW() - make_interval(days => :d)"),
                    {"d": snap_days},
                )).fetchall()
                for row in snap_rows:
                    for path in [row.ref_photo, row.live_photo]:
                        if path and path.startswith("/snapshots/"):
                            try:
                                os.remove(f"/app{path}")
                            except OSError:
                                pass
                # DB dan o'chiramiz
                await db.execute(
                    _text("DELETE FROM compare_snapshots WHERE created_at < NOW() - make_interval(days => :d)"),
                    {"d": snap_days},
                )
                await db.execute(
                    _text("DELETE FROM audit_logs WHERE created_at < NOW() - make_interval(days => :d)"),
                    {"d": log_days},
                )
                await db.commit()
                logger.info(f"[cleanup] snapshots >{snap_days} kun, audit_logs >{log_days} kun o'chirildi")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"[cleanup] Xato: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: modellarni oldindan yuklash — request vaqtida memory spike bo'lmasin."""
    import asyncio

    def _preload():
        try:
            from app.core.face_engine import get_face_app
            get_face_app()
            logger.info("[startup] InsightFace modeli yuklandi")
        except Exception as e:
            logger.warning(f"[startup] InsightFace yuklanmadi: {e}")

        try:
            from app.core.anti_spoof_onnx import preload_models
            loaded = preload_models()
            if loaded:
                logger.info(f"[startup] AntiSpoofing ansambl yuklandi: {', '.join(loaded)}")
            else:
                logger.warning("[startup] AntiSpoofing model fayllari topilmadi — o'tkazib yuborildi")
        except Exception as e:
            logger.warning(f"[startup] AntiSpoofing yuklanmadi: {e}")

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _preload)

    # Ensure snapshot tables exist (safe for existing DBs where init.sql already ran)
    try:
        from sqlalchemy import text as _t
        from app.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as _db:
            await _db.execute(_t("""
                CREATE TABLE IF NOT EXISTS compare_snapshots (
                    id BIGSERIAL PRIMARY KEY,
                    request_id UUID UNIQUE NOT NULL,
                    ref_photo TEXT, live_photo TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """))
            await _db.execute(_t("""
                CREATE TABLE IF NOT EXISTS person_verify_snapshots (
                    id BIGSERIAL PRIMARY KEY,
                    person_id VARCHAR(255),
                    org_id UUID,
                    ref_photo TEXT, live_photo TEXT,
                    embedding vector(512),
                    similarity FLOAT, result VARCHAR(30),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """))
            await _db.commit()
    except Exception as e:
        logger.warning(f"[startup] snapshot tables ensure failed: {e}")

    cleanup_task = asyncio.create_task(_periodic_cleanup())
    yield
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass

openapi_tags = [
    {
        "name": "Salomatlik",
        "description": "Tizim holati va versiya ma'lumotlari.",
    },
    {
        "name": "Face Core",
        "description": (
            "Yuzni **ro'yxatdan o'tkazish**, **tasdiqlash (1:1)** va **aniqlash (1:N)** uchun asosiy endpointlar. "
            "InsightFace (ArcFace/RetinaFace) modellaridan foydalaniladi. "
            "Rasm `base64` string yoki `http(s)://` URL ko'rinishida berilishi mumkin. "
            "\n\n**WebSocket endpointlar:**\n"
            "- `WS /identify/ws?api_key=...` — real-vaqtda yuz aniqlash\n"
            "- `WS /liveness/ws?api_key=...` — liveness detection (MiniFASNetV2SE ONNX)"
        ),
    },
    {
        "name": "Yuz Tahlili",
        "description": (
            "Qo'shimcha tahlil endpointlari:\n\n"
            "- **His-tuyg'u** — `POST /analyze-emotion` (base64/URL yoki fayl)\n"
            "- **Solishtirish** — `POST /compare-faces` (1 vs N rasm, yoki 2 fayl)\n"
            "- **To'liq tekshiruv** — `POST /face-inspect` (detect + recognize + emotion)\n"
            "- **Mavjudlik** — `POST /check-face` (yuz bazada bormi)\n"
            "- **Statistika** — `GET /stats`\n"
            "- **Fayl orqali** — `POST /enroll/upload`, `POST /recognize/upload`"
        ),
    },
    {
        "name": "Employees",
        "description": (
            "Hodimlarni boshqarish: JSON import, ro'yxat, rasm yangilash, o'chirish. "
            "Barcha so'rovlarda `x-api-key` header talab qilinadi."
        ),
    },
    {
        "name": "Logs",
        "description": (
            "Audit log: barcha `enroll / verify / identify` operatsiyalari yozib boriladi. "
            "Superadmin Bearer token yoki tashkilot API key bilan kirish mumkin. "
            "\n\n**WebSocket:** `WS /logs/stream?api_key=...` — real-vaqt log oqimi."
        ),
    },
]

description = """
## Yuzni Tanish API

**InsightFace** chuqur o'rganish modellariga asoslangan yuz tanish tizimi (ArcFace · RetinaFace).

---

### Imkoniyatlar
| Funksiya | Metod | Endpoint |
|----------|-------|----------|
| Yuz ro'yxatdan o'tkazish | `POST` | `/enroll` |
| Ommaviy ro'yxatdan o'tkazish | `POST` | `/enroll/batch` |
| Fayl orqali ro'yxat | `POST` | `/enroll/upload` |
| 1:1 Tasdiqlash | `POST` | `/verify` |
| 1:N Aniqlash | `POST` | `/identify` |
| Fayl orqali aniqlash | `POST` | `/recognize/upload` |
| Real-vaqt WebSocket | `WS` | `/identify/ws?api_key=...` |
| Liveness detection | `WS` | `/liveness/ws?api_key=...` |
| His-tuyg'u tahlili | `POST` | `/analyze-emotion` |
| Yuzlarni solishtirish | `POST` | `/compare-faces` |
| To'liq tekshiruv | `POST` | `/face-inspect` |
| Hodimlarni import | `POST` | `/employees/import` |
| Audit loglar | `GET` | `/logs` |
| Tizim holati | `GET` | `/health` |

---

### Autentifikatsiya
Yuqori o'ng burchakdagi **Authorize** tugmasini bosib API kalitingizni kiriting.

Barcha so'rovlarda `x-api-key` header majburiy:
```
x-api-key: <tashkilot-yoki-loyiha-api-key>
```

> **Loyiha kaliti** (`pk_...`) o'sha loyihaning schema'siga yo'naltiradi.
> **Tashkilot kaliti** (`ok_...`) esa asosiy org schema'siga kiradi.

---

### Rasm formati
Barcha `image` maydonlari quyidagi formatlarni qabul qiladi:

| Format | Misol |
|--------|-------|
| Base64 (data URL) | `data:image/jpeg;base64,/9j/4AAQ...` |
| Toza base64 | `/9j/4AAQSkZJRgAB...` |
| HTTP/HTTPS URL | `https://example.com/photo.jpg` |

> Rasm kamida **200×200 px**, yuz aniq ko'rinib turishi kerak.

---

### Anti-spoofing
Tashkilot yoki loyiha sozlamalarida `anti_spoofing: true` bo'lsa,
har bir `enroll / verify / identify` so'rovida liveness tekshiruvi avtomatik bajariladi.
Soxta yuz aniqlansa — `403 Forbidden` qaytariladi.

---

### Xatolar
| Kod | Ma'no |
|-----|-------|
| `400` | Rasmda yuz topilmadi yoki noto'g'ri so'rov |
| `401` | API key yo'q yoki yaroqsiz |
| `403` | Soxta yuz, muddati o'tgan yoki faol bo'lmagan akkaunt |
| `404` | Shaxs topilmadi |
| `409` | Ushbu yuz boshqa ID bilan allaqachon ro'yxatda |
| `429` | Oylik kvota tugagan |
| `500` | Ichki server xatosi |
"""

_is_prod = os.getenv("ENVIRONMENT", "development") == "production"

app = FastAPI(
    title="Yuzni Tanish API",
    description=description,
    version="1.0.0",
    contact={
        "name": "Face Core API",
        "email": "support@example.com",
    },
    license_info={
        "name": "Private",
    },
    openapi_tags=openapi_tags,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

from app.config import settings as _settings
_cors_origins = [o.strip() for o in _settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(face_router)
app.include_router(analyze_router)
app.include_router(logs_router)
app.include_router(employees_router)
app.include_router(session_router)

# Snapshot rasmlari uchun static fayl serveri
_SNAP_DIR = "/app/snapshots"
os.makedirs(_SNAP_DIR, exist_ok=True)
app.mount("/snapshots", StaticFiles(directory=_SNAP_DIR), name="snapshots")

# Hodim rasmlari uchun static fayl serveri
_PHOTOS_DIR = "/app/photos"
os.makedirs(_PHOTOS_DIR, exist_ok=True)
app.mount("/photos", StaticFiles(directory=_PHOTOS_DIR), name="photos")


@app.get("/health", tags=["Salomatlik"], summary="Tizim holati")
async def health():
    """API ning joriy holatini qaytaradi."""
    return {"status": "ok", "service": "face-core"}


# ─── Boyitilgan OpenAPI schema ────────────────────────────────

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        tags=app.openapi_tags,
    )

    # x-api-key security scheme — Swagger UI'da "Authorize" tugmasi paydo bo'ladi
    schema.setdefault("components", {})["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "x-api-key",
            "description": (
                "Tashkilot yoki loyiha API kaliti.\n\n"
                "- **Tashkilot kaliti** — `ok_xxxxxxxx` (org-level schema)\n"
                "- **Loyiha kaliti** — `pk_xxxxxxxx` (project-level schema)\n\n"
                "Kalitni Organization servisi orqali oling: "
                "`GET /api/v1/organizations/{slug}/api-key`"
            ),
        }
    }
    schema["security"] = [{"ApiKeyAuth": []}]

    # Serverlar ro'yxati
    schema["servers"] = [
        {"url": "http://localhost:6003", "description": "Gateway (tavsiya etiladi)"},
        {"url": "http://localhost:6006", "description": "Face Core — to'g'ridan-to'g'ri"},
    ]

    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
