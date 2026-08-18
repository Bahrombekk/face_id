import io
import json
import time
import uuid
import random
import asyncio
import tempfile
import os
from collections import deque
from typing import Optional
import numpy as np
from fastapi import APIRouter, Body, Header, HTTPException, Depends, Request, Query, WebSocket, WebSocketDisconnect, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.db.database import get_db, AsyncSessionLocal
from app.core.face_engine import (
    extract_embedding, cosine_similarity, load_image_from_source,
    extract_face_info, extract_liveness_frame,
)
from app.core.anti_spoof_onnx import check_spoof, check_spoof_detailed
from app.core.phone_detect_onnx import detect_screens, face_in_screens
from app.core.screen_replay import letterbox_screen
from app.core.spoof_engine import score_spoof
from app.core.logger import write_audit_log
from app.config import settings
from app.core.webhook import schedule_webhook
from app.schemas.face import (
    EnrollRequest, EnrollResponse,
    BatchEnrollRequest, BatchEnrollResponse,
    VerifyRequest, VerifyResponse,
    IdentifyRequest, IdentifyResponse, IdentifyMatch,
    LivenessCheckRequest, LivenessCheckResponse,
    PersonOut,
)

router = APIRouter(tags=["Face Core"])


# ─── Helpers ─────────────────────────────────────────────────

def _vec_str(arr: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.8f}" for x in arr.tolist()) + "]"


def _parse_vec(val) -> np.ndarray:
    if isinstance(val, str):
        return np.array([float(x) for x in val.strip("[]").split(",")])
    return np.array(val)


def _snapshot_bytes(src: str) -> bytes | None:
    """base64 yoki URL rasm manbasini xom baytga aylantiradi (xatoda None)."""
    try:
        if src.startswith("http://") or src.startswith("https://"):
            from app.core.face_engine import _assert_public_url
            _assert_public_url(src)  # SSRF himoyasi
            import requests as _rq
            r = _rq.get(src, timeout=15, allow_redirects=False,
                        headers={"User-Agent": "FaceID-Platform/1.0"})
            r.raise_for_status()
            return r.content
        import base64 as _b64
        raw = src.split(",", 1)[1] if "," in src else src
        return _b64.b64decode(raw)
    except Exception as e:
        print(f"[snapshot] probe rasmni o'qib bo'lmadi: {e}")
        return None


async def _save_probe_snapshot(image_src: str) -> str | None:
    """REST identify/verify'ga yuborilgan (probe) rasmni snapshot qilib saqlaydi —
    Logs sahifasida qator ochilganda rasm ko'rinishi uchun (request_id orqali).
    Xatoda None qaytaradi — audit yozuvi rasmsiz davom etadi (fail-open)."""
    data = _snapshot_bytes(image_src)
    if data is None:
        return None
    try:
        snap_id = str(uuid.uuid4())
        _snap_dir = "/app/snapshots"
        os.makedirs(_snap_dir, exist_ok=True)
        with open(f"{_snap_dir}/{snap_id}_live.jpg", "wb") as f:
            f.write(data)
        async with AsyncSessionLocal() as snap_db:
            await snap_db.execute(
                text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) "
                     "VALUES (CAST(:rid AS uuid), :r, :l)"),
                {"rid": snap_id, "r": None, "l": f"/snapshots/{snap_id}_live.jpg"})
            await snap_db.commit()
        return snap_id
    except Exception as e:
        print(f"[snapshot] probe saqlash xato: {e}")
        return None


async def _save_probe_snapshot_img(img_bgr) -> str | None:
    """Dekodlangan kadrni (BGR numpy) snapshot qilib saqlaydi.

    _save_probe_snapshot'dan farqi: manbani QAYTA yuklamaydi — URL manbada
    ikkinchi fetch konteyner ichidan sekin/yiqilib (hairpin), request_id bo'sh
    qolar va so'rov 15s ga cho'zilardi. Xatoda None (fail-open)."""
    try:
        import cv2 as _cv
        ok, buf = _cv.imencode(".jpg", img_bgr, [int(_cv.IMWRITE_JPEG_QUALITY), 90])
        if not ok:
            return None
        snap_id = str(uuid.uuid4())
        _snap_dir = "/app/snapshots"
        os.makedirs(_snap_dir, exist_ok=True)
        with open(f"{_snap_dir}/{snap_id}_live.jpg", "wb") as f:
            f.write(buf.tobytes())
        async with AsyncSessionLocal() as snap_db:
            await snap_db.execute(
                text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) "
                     "VALUES (CAST(:rid AS uuid), :r, :l)"),
                {"rid": snap_id, "r": None, "l": f"/snapshots/{snap_id}_live.jpg"})
            await snap_db.commit()
        return snap_id
    except Exception as e:
        print(f"[snapshot] probe (img) saqlash xato: {e}")
        return None


async def _get_context(
    db: AsyncSession,
    api_key: Optional[str] = None,
    request: Optional[Request] = None,
) -> dict:
    """Resolve context from proj-* API key OR admin JWT cookie.

    - `proj-*` key → loyiha konteksti (proj_id to'ldiriladi)
    - JWT cookie  → admin konteksti (proj_id = None, hammani ko'radi)
    """
    # Read global settings (singleton)
    settings_row = (await db.execute(text("SELECT settings FROM settings WHERE id = 1"))).fetchone()
    if not settings_row:
        raise HTTPException(status_code=500, detail="Global sozlamalar topilmadi")
    global_settings = settings_row.settings or {}

    def _build(proj_id: Optional[str], project_key: Optional[str],
               proj_settings: Optional[dict] = None) -> dict:
        ps = proj_settings or {}
        return {
            "proj_id": proj_id,
            "project_key": project_key,
            "is_admin": proj_id is None,
            "threshold": ps.get("threshold", global_settings.get("threshold", 0.45)),
            "model": global_settings.get("recognition_model", "ArcFace"),
            "det_model": global_settings.get("detection_model", "RetinaFace"),
            "anti_spoofing": ps.get("anti_spoofing", global_settings.get("anti_spoofing", False)),
            "spoof_threshold": ps.get("spoof_threshold", global_settings.get("spoof_threshold", 0.5)),
            "spoof_engine": ps.get("spoof_engine", global_settings.get("spoof_engine", "ensemble")),
            "save_snapshots": bool(ps.get("save_snapshots", global_settings.get("save_snapshots", True))),
            "cloud_liveness": bool(ps.get("cloud_liveness", global_settings.get("cloud_liveness", False))),
            "motion_challenge": bool(ps.get("motion_challenge", global_settings.get("motion_challenge", False))),
            # Liveness'dan keyin bazadan qidirish (1:N/1:1 identify). False bo'lsa —
            # sof liveness (live/spoof), bazaga TEGMAYDI. Enroll'siz 1:1 (etalon
            # rasm + /compare) loyihalari uchun false qilinadi — aks holda har
            # sessiya "not_found" audit bo'lib qoladi.
            "liveness_identify": bool(ps.get("liveness_identify", global_settings.get("liveness_identify", True))),
            "adaptive_learning": global_settings.get("adaptive_learning", False),
            "adaptive_weight": global_settings.get("adaptive_weight", 0.3),
            "settings": global_settings,
        }

    # 1. proj-* key
    if api_key:
        proj = (await db.execute(
            text("SELECT id, key, settings, is_active FROM projects WHERE key = :key"),
            {"key": api_key}
        )).fetchone()
        if not proj:
            raise HTTPException(status_code=401, detail="API key yaroqsiz")
        if not proj.is_active:
            raise HTTPException(status_code=403, detail="Loyiha faol emas")
        return _build(str(proj.id), proj.key, proj.settings or {})

    # 2. Admin JWT cookie
    if request is not None:
        token = request.cookies.get("access_token")
        if token:
            try:
                import jwt as _pyjwt
                _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
                return _build(proj_id=None, project_key=None)
            except Exception:
                pass

    raise HTTPException(status_code=401, detail="Auth kerak")


def _ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")


def _key_prefix(api_key: Optional[str]) -> Optional[str]:
    if not api_key:
        return None
    return api_key[:12] + "..."


async def _extract_async(image_source: str):
    """Run CPU-bound extract_embedding in thread pool.
    Raises HTTPException(400) for invalid image format."""
    loop = asyncio.get_event_loop()
    try:
        return await loop.run_in_executor(None, extract_embedding, image_source)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _save_photo_file(photo_b64: str, person_ext_id: str) -> str:
    """Save photo to disk as JPEG 512px, return URL path for frontend.
    Files are stored at /app/photos/{person}/{timestamp}.jpg
    and served via /api/photos/... (nginx → gateway → face-core static)."""
    import os, time, base64 as _b64
    from io import BytesIO
    from PIL import Image as _Img

    data = photo_b64.split(",", 1)[1] if "," in photo_b64 else photo_b64
    try:
        img = _Img.open(BytesIO(_b64.b64decode(data))).convert("RGB")
        img.thumbnail((512, 512), _Img.LANCZOS)
    except Exception:
        return photo_b64  # rasm noto'g'ri bo'lsa fallback

    safe_pid = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(person_ext_id))[:64]

    dir_path = f"/app/photos/{safe_pid}"
    os.makedirs(dir_path, exist_ok=True)

    filename = f"{int(time.time() * 1000)}.jpg"
    img.save(f"{dir_path}/{filename}", format="JPEG", quality=85, optimize=True)
    return f"/api/photos/{safe_pid}/{filename}"


async def _audit(db: AsyncSession, ctx: dict, **kwargs) -> None:
    """write_audit_log shortcut — ctx dan project_key ni avtomatik oladi."""
    await write_audit_log(
        db,
        project_key=ctx.get("project_key"),
        **kwargs,
    )


async def _auth_admin_or_project(
    db: AsyncSession,
    request: Request,
    x_api_key: Optional[str],
) -> dict:
    """Admin JWT cookie YOKI proj-* API key — ikkalasi ham qabul qilinadi.

    Qaytaradi:
      - proj-* key bo'lsa: to'liq ctx (_get_context javobi)
      - Admin JWT bo'lsa: {"is_admin": True, "proj_id": None, "project_key": None, ...sozlamalar}
    """
    if x_api_key:
        return await _get_context(db, x_api_key, request)

    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(401, "Auth kerak")
    try:
        import jwt as _pyjwt
        _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "Token yaroqsiz")

    # Admin uchun global ctx — loyiha doirasi yo'q, global settings'dan o'qiladi
    row = (await db.execute(
        text("SELECT settings FROM settings WHERE id = 1")
    )).fetchone()
    s = row.settings if row and row.settings else {}
    return {
        "is_admin": True,
        "proj_id": None,
        "project_key": None,
        "threshold": float(s.get("threshold", 0.45)),
        "model": s.get("recognition_model", "ArcFace"),
        "det_model": s.get("detection_model", "RetinaFace"),
        "anti_spoofing": bool(s.get("anti_spoofing", False)),
        "adaptive_learning": bool(s.get("adaptive_learning", False)),
        "adaptive_weight": float(s.get("adaptive_weight", 0.3)),
        "settings": s,
    }


async def _resolve_person_scoped(db: AsyncSession, ctx: dict, external_id: str):
    """external_id bo'yicha person.id ni qaytaradi, LEKIN faqat u chaqiruvchi
    loyihaga (to'g'ridan yoki division orqali) bog'langan bo'lsa. Admin uchun
    (proj_id=None) doira qo'llanmaydi. Topilmasa/boshqa loyihaniki bo'lsa None.

    Bu tenantlararo o'qish/o'zgartirish/o'chirishning oldini oladi: har bir
    by-external_id endpoint avval shu helper orqali id ni olishi shart.
    """
    proj_id = ctx.get("proj_id")
    if proj_id is None:
        row = (await db.execute(
            text('SELECT id FROM persons WHERE external_id = :eid'),
            {"eid": external_id}
        )).fetchone()
        return row.id if row else None

    row = (await db.execute(
        text('''
            WITH project_person_ids AS (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
            SELECT p.id FROM persons p
            WHERE p.external_id = :eid
              AND p.id IN (SELECT person_id FROM project_person_ids)
        '''),
        {"eid": external_id, "proj_id": proj_id}
    )).fetchone()
    return row.id if row else None


# ─── Enroll ──────────────────────────────────────────────────

_ERR = lambda msg: {"application/json": {"example": {"detail": msg}}}

_COMMON_ERRORS = {
    400: {"description": "Rasmda yuz topilmadi yoki noto'g'ri format", "content": _ERR("Rasmda yuz topilmadi")},
    401: {"description": "API key yo'q yoki yaroqsiz", "content": _ERR("API key yaroqsiz")},
    403: {"description": "Soxta yuz, muddati o'tgan yoki faol bo'lmagan akkaunt", "content": _ERR("Soxta yuz aniqlandi (score: 0.31)")},
    429: {"description": "Oylik kvota tugagan", "content": _ERR("Oylik kvota tugagan")},
}


@router.post(
    "/enroll",
    response_model=EnrollResponse,
    summary="Yuz ro'yxatdan o'tkazish",
    description=(
        "Bir shaxsning yuzini bazaga qo'shadi yoki mavjud yuzga yangi vektor qo'shadi.\n\n"
        "- `image` — base64 yoki `https://` URL\n"
        "- `person_id` — tashqi ID (hodim raqami, UUID va h.k.)\n"
        "- `metadata` — ixtiyoriy qo'shimcha ma'lumotlar (ism, bo'lim va h.k.)\n\n"
        "**Anti-spoofing** tashkilot sozlamalarida yoqilgan bo'lsa avtomatik tekshiriladi.\n\n"
        "**Natijalar:**\n"
        "- `enrolled` — yangi shaxs bazaga qo'shildi\n"
        "- `vector_added` — mavjud shaxsga yangi yuz vektori qo'shildi (aniqlik oshadi)\n\n"
        "**Bir yuzni ikki xil ID bilan ro'yxatdan o'tkazish mumkin emas** — `409` qaytariladi."
    ),
    responses={
        **_COMMON_ERRORS,
        409: {
            "description": "Bu yuz boshqa shaxs ID bilan allaqachon ro'yxatdan o'tgan",
            "content": _ERR("Bu yuz allaqachon 'EMP-005' ID bilan ro'yxatdan o'tgan (o'xshashlik: 89%)"),
        },
    },
)
async def enroll(
    body: EnrollRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)

    result = await _extract_async(body.image)
    latency = int((time.monotonic() - t0) * 1000)

    if result is None:
        await write_audit_log(
            db,
            action="enroll", person_id=body.person_id,
            result="no_face", model=ctx["model"], detection_model=ctx["det_model"],
            latency_ms=latency, ip_address=_ip(request),
            api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        raise HTTPException(status_code=400, detail="Rasmda yuz topilmadi")

    embedding, quality, _m = result

    # Anti-spoofing check (only if enabled)
    liveness_score = None
    if ctx["anti_spoofing"]:
        try:
            img = load_image_from_source(body.image)
            _det = score_spoof(img, _m["bbox"], ctx.get("spoof_engine", "ensemble"))
            liveness_score = _det["score"]
            print(f"[anti_spoof] engine={_det.get('engine')} fx={_det['facenox']} mv={_det['minivision']} "
                  f"flip={_det.get('flip')} score={liveness_score} ctx={_det['context_scale']}")
            is_live = liveness_score >= ctx.get("spoof_threshold", 0.5)
            if not is_live:
                # Spoof kadri HAR DOIM saqlanadi (hujum dalili)
                _snap_id = await _save_probe_snapshot(body.image)
                await write_audit_log(
                    db,
                    action="enroll", person_id=body.person_id,
                    result="spoof", model=ctx["model"],
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
                    project_key=ctx["project_key"],
                    request_id=_snap_id,
                )
                await db.commit()
                raise HTTPException(status_code=403, detail=f"Soxta yuz aniqlandi (score: {liveness_score})")
        except HTTPException:
            raise
        except Exception as _spoof_err:
            # FAIL CLOSED — spoof tekshiruvi xato bersa o'tkazib yubormaymiz
            print(f"[anti_spoof] enroll tekshiruv xatosi: {_spoof_err}")
            raise HTTPException(status_code=403, detail="Liveness tekshirib bo'lmadi")

    emb_str = _vec_str(embedding)

    proj_id = ctx["proj_id"]

    # ── 1. Duplicate face check ───────────────────────────────────────────
    dup_threshold = max(ctx["threshold"], 0.75)
    dup_rows = (await db.execute(text(f"""
        WITH project_person_ids AS (
            SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
            UNION
            SELECT dp.person_id FROM division_persons dp
            JOIN project_divisions pd ON pd.division_id = dp.division_id
            WHERE pd.project_id = CAST(:proj_id AS uuid)
        )
        SELECT p.external_id, fe.quality,
               1 - (fe.embedding <=> '{emb_str}'::vector) AS similarity
        FROM face_embeddings fe
        JOIN persons p ON p.id = fe.person_id
        WHERE p.id IN (SELECT person_id FROM project_person_ids)
        ORDER BY fe.embedding <=> '{emb_str}'::vector
        LIMIT 1
    """), {"proj_id": proj_id})).fetchall()

    if dup_rows:
        best = dup_rows[0]
        if float(best.similarity) >= dup_threshold and best.external_id != body.person_id:
            await write_audit_log(
                db,
                action="enroll", person_id=body.person_id,
                result="duplicate_face", confidence=float(best.similarity),
                model=ctx["model"], detection_model=ctx["det_model"],
                latency_ms=int((time.monotonic() - t0) * 1000),
                ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
                project_key=ctx["project_key"],
            )
            await db.commit()
            raise HTTPException(
                status_code=409,
                detail=f"Bu yuz allaqachon '{best.external_id}' ID bilan ro'yxatdan o'tgan "
                       f"(o'xshashlik: {float(best.similarity):.0%}). "
                       f"Bir yuzni ikki xil ID bilan saqlash mumkin emas."
            )

    # ── 2. Get or create person in public schema ─────────────────────
    person_result = await db.execute(
        text('SELECT id FROM persons WHERE external_id = :eid'),
        {"eid": body.person_id}
    )
    person_row = person_result.fetchone()

    if person_row:
        person_id = person_row.id
        # INSERT new vector (multi-vector: one person can have multiple face embeddings)
        await db.execute(
            text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
            {"pid": person_id, "q": float(quality)}
        )
        action_result = "vector_added"
    else:
        person_id = uuid.uuid4()
        meta = body.metadata or {}
        meta = {**meta, "enrolled_project_id": proj_id}
        meta_json = json.dumps(meta)
        await db.execute(
            text("INSERT INTO persons (id, external_id, metadata) VALUES (:id, :eid, CAST(:meta AS jsonb))"),
            {"id": person_id, "eid": body.person_id, "meta": meta_json}
        )
        await db.execute(
            text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
            {"pid": person_id, "q": float(quality)}
        )
        action_result = "enrolled"

    # ── Save photo to person_photos (so it shows in Employees section) ────
    if body.image:
        photo_url = _save_photo_file(body.image, body.person_id)
        await db.execute(
            text('UPDATE person_photos SET is_current = FALSE WHERE person_id = CAST(:pid AS uuid)'),
            {"pid": str(person_id)}
        )
        await db.execute(
            text('''INSERT INTO person_photos (person_id, photo_b64, is_current, quality)
                     VALUES (CAST(:pid AS uuid), :photo, TRUE, :q)'''),
            {"pid": str(person_id), "photo": photo_url, "q": float(quality)}
        )

    # ── 3. Link person to project ──────────────────────────────────
    await db.execute(
        text("INSERT INTO project_persons (project_id, person_id) VALUES (CAST(:proj_id AS uuid), :per_id) ON CONFLICT DO NOTHING"),
        {"proj_id": ctx["proj_id"], "per_id": person_id}
    )

    await write_audit_log(
        db,
        action="enroll", person_id=body.person_id,
        result=action_result, confidence=float(quality),
        model=ctx["model"], detection_model=ctx["det_model"],
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
    )
    await db.commit()

    schedule_webhook(ctx["settings"], "face.enrolled", ctx["project_key"], {
        "person_id": body.person_id, "quality": round(float(quality), 4), "result": action_result,
    })

    msg_map = {
        "enrolled": "Yuz muvaffaqiyatli ro'yxatdan o'tkazildi",
        "vector_added": "Yangi yuz vektori qo'shildi (aniqlik oshdi)",
    }
    return EnrollResponse(
        success=True, person_id=body.person_id,
        quality=round(float(quality), 4),
        message=msg_map.get(action_result, "Yuz muvaffaqiyatli saqlandi")
    )


# ─── Batch Enroll ─────────────────────────────────────────────

@router.post(
    "/enroll/batch",
    response_model=BatchEnrollResponse,
    summary="Ommaviy yuz ro'yxatdan o'tkazish",
    description=(
        "Bir so'rovda maksimal **100 ta** shaxsni ro'yxatdan o'tkazadi.\n\n"
        "Har bir element uchun `person_id` va `image` (base64/URL) majburiy.\n\n"
        "Muvaffaqiyatli va muvaffaqiyatsiz natijalar alohida ro'yxatda qaytariladi:\n"
        "- `success` — muvaffaqiyatli ro'yxatdan o'tganlar\n"
        "- `failed` — xato sababi bilan\n\n"
        "**Batch uchun anti-spoofing ishlamaydi** — ommaviy import uchun mo'ljallangan."
    ),
    responses={
        400: {"description": "100 dan ortiq item", "content": _ERR("Maksimal 100 ta item bir so'rovda")},
        401: _COMMON_ERRORS[401],
        429: _COMMON_ERRORS[429],
    },
)
async def enroll_batch(
    body: BatchEnrollRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)

    if len(body.items) > 100:
        raise HTTPException(status_code=400, detail="Maksimal 100 ta item bir so'rovda")

    success_list = []
    failed_list = []
    loop = asyncio.get_event_loop()

    for item in body.items:
        try:
            result = await loop.run_in_executor(None, extract_embedding, item.image)
            if result is None:
                failed_list.append({"person_id": item.person_id, "error": "Yuz topilmadi"})
                continue

            embedding, quality, _ = result
            emb_str = _vec_str(embedding)

            person_result = await db.execute(
                text('SELECT id FROM persons WHERE external_id = :eid'),
                {"eid": item.person_id}
            )
            person_row = person_result.fetchone()

            if person_row:
                pid = person_row.id
                # Yangi vektor QO'SHAMIZ (ko'p-vektor) — boshqa loyihaning
                # mavjud vektorini UPDATE bilan yozib yubormaymiz.
                await db.execute(
                    text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
                    {"pid": pid, "q": float(quality)}
                )
            else:
                pid = uuid.uuid4()
                meta_json = json.dumps(item.metadata or {})
                await db.execute(
                    text("INSERT INTO persons (id, external_id, metadata) VALUES (:id, :eid, CAST(:meta AS jsonb))"),
                    {"id": pid, "eid": item.person_id, "meta": meta_json}
                )
                await db.execute(
                    text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
                    {"pid": pid, "q": float(quality)}
                )

            # Link person to project
            await db.execute(
                text("INSERT INTO project_persons (project_id, person_id) VALUES (CAST(:proj_id AS uuid), :per_id) ON CONFLICT DO NOTHING"),
                {"proj_id": ctx["proj_id"], "per_id": pid}
            )
            success_list.append({"person_id": item.person_id, "quality": round(float(quality), 4)})

        except Exception as e:
            failed_list.append({"person_id": item.person_id, "error": str(e)})

    await db.commit()
    return BatchEnrollResponse(
        success=success_list,
        failed=failed_list,
        total=len(body.items),
        enrolled=len(success_list),
    )


# ─── Verify 1:1 ──────────────────────────────────────────────

@router.post(
    "/verify",
    response_model=VerifyResponse,
    summary="Yuzni tasdiqlash (1:1)",
    description=(
        "Berilgan rasm va `person_id` ni solishtiradi — **1:1 verification**.\n\n"
        "- `match: true` — yuz bazadagi person bilan mos keladi\n"
        "- `confidence` — o'xshashlik koeffitsienti (0.0 – 1.0)\n"
        "- `threshold` — tashkilot sozlamalarida belgilangan chegara\n"
        "- `liveness_score` — anti-spoofing balli (`null` = tekshirilmagan)\n\n"
        "Agar tashkilotda anti-spoofing yoqilgan bo'lsa, soxta yuz (`spoof`) aniqlanganda `403` qaytariladi."
    ),
    responses={
        **_COMMON_ERRORS,
        404: {"description": "Berilgan person_id bazada topilmadi", "content": _ERR("Bu person topilmadi")},
    },
)
async def verify(
    body: VerifyRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]

    result = await _extract_async(body.image)
    if result is None:
        await write_audit_log(
            db,
            action="verify", person_id=body.person_id,
            result="no_face", model=ctx["model"],
            latency_ms=int((time.monotonic() - t0) * 1000),
            ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        raise HTTPException(status_code=400, detail="Rasmda yuz topilmadi")

    query_emb, _, _m = result

    # Anti-spoofing
    liveness_score = None
    if ctx["anti_spoofing"]:
        try:
            img = load_image_from_source(body.image)
            _det = score_spoof(img, _m["bbox"], ctx.get("spoof_engine", "ensemble"))
            liveness_score = _det["score"]
            print(f"[anti_spoof] engine={_det.get('engine')} fx={_det['facenox']} mv={_det['minivision']} "
                  f"flip={_det.get('flip')} score={liveness_score} ctx={_det['context_scale']}")
            is_live = liveness_score >= ctx.get("spoof_threshold", 0.5)
            if not is_live:
                _snap_id = await _save_probe_snapshot(body.image)  # spoof — har doim
                await write_audit_log(
                    db,
                    action="verify", person_id=body.person_id,
                    result="spoof", model=ctx["model"],
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
                    project_key=ctx["project_key"],
                    request_id=_snap_id,
                )
                await db.commit()
                raise HTTPException(status_code=403, detail="Soxta yuz aniqlandi")
        except HTTPException:
            raise
        except Exception as _spoof_err:
            # FAIL CLOSED — spoof tekshiruvi xato bersa o'tkazib yubormaymiz
            print(f"[anti_spoof] tekshiruv xatosi: {_spoof_err}")
            raise HTTPException(status_code=403, detail="Liveness tekshirib bo'lmadi")

    proj_id = ctx["proj_id"]
    emb_str = _vec_str(query_emb)
    # Top-3 o'rtacha: bitta yaxshi/yomon embedding yolg'on natija bermasligi uchun
    # eng yaqin 3 ta embedding o'rtachasini olamiz (MIN o'rniga AVG(top 3))
    conf_row = (await db.execute(
        text('''
            SELECT AVG(sim) AS confidence
            FROM (
                SELECT 1 - (fe.embedding <=> CAST(:vec AS vector)) AS sim
                FROM face_embeddings fe
                JOIN persons p ON p.id = fe.person_id
                WHERE p.external_id = :eid
                AND p.id IN (
                    SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                    UNION
                    SELECT dp.person_id FROM division_persons dp
                    JOIN project_divisions pd ON pd.division_id = dp.division_id
                    WHERE pd.project_id = CAST(:proj_id AS uuid)
                )
                ORDER BY (fe.embedding <=> CAST(:vec AS vector))
                LIMIT 3
            ) top_k
        '''),
        {"vec": emb_str, "eid": body.person_id, "proj_id": proj_id}
    )).fetchone()

    if not conf_row or conf_row.confidence is None:
        print(f"[verify] TOPILMADI: person='{body.person_id}' bazada yo'q")
        await write_audit_log(
            db,
            action="verify", person_id=body.person_id,
            result="not_found", model=ctx["model"],
            latency_ms=int((time.monotonic() - t0) * 1000),
            ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        raise HTTPException(status_code=404, detail="Bu person topilmadi")

    confidence = float(conf_row.confidence)
    matched = confidence >= threshold
    status = "MOS" if matched else "MOS EMAS"
    print(f"[verify] {status}: person='{body.person_id}', conf={confidence:.4f}, threshold={threshold}")

    _snap_id = await _save_probe_snapshot(body.image) if ctx.get("save_snapshots", True) else None
    await write_audit_log(
        db,
        action="verify", person_id=body.person_id,
        result="match" if matched else "no_match",
        confidence=round(float(confidence), 4),
        model=ctx["model"],
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
        request_id=_snap_id,
    )
    await db.commit()

    schedule_webhook(ctx["settings"], "face.verified", ctx["project_key"], {
        "person_id": body.person_id, "match": matched,
        "confidence": round(float(confidence), 4), "threshold": threshold,
    })

    return VerifyResponse(
        match=matched, confidence=round(float(confidence), 4),
        person_id=body.person_id, threshold=threshold,
        liveness_score=liveness_score,
    )


# ─── Liveness check (bir kadr, WS'siz) ───────────────────────

@router.post(
    "/liveness/check",
    response_model=LivenessCheckResponse,
    summary="Bir kadrlik liveness tekshiruvi (WS'siz)",
    description=(
        "Bitta rasmni sozlamadagi anti-spoof engine (masalan **FLIP**) bilan tekshiradi — "
        "WebSocket oqimisiz, oddiy HTTP so'rov.\n\n"
        "Sekin/beqaror internetda `liveness/ws` o'rniga ishlatiladi: klient bitta kadr "
        "yuboradi, javobda jonlilik balli keladi. Harakat (blink/bosh) TALAB QILINMAYDI — "
        "tekshiruv faqat tekstura + telefon/ekran signallariga asoslanadi.\n\n"
        "- `live: true` — jonli yuz (score ≥ threshold va telefon/ekran aniqlanmagan)\n"
        "- `status: too_far/too_close` — yuz masofasi noto'g'ri, kadr baholanmadi"
    ),
    responses={
        **_COMMON_ERRORS,
        400: {"description": "Rasmda yuz topilmadi yoki rasm yaroqsiz", "content": _ERR("Rasmda yuz topilmadi")},
    },
)
async def liveness_check(
    body: LivenessCheckRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)
    engine = ctx.get("spoof_engine", "ensemble")
    spoof_thr = float(ctx.get("spoof_threshold", 0.5))

    loop = asyncio.get_event_loop()
    try:
        info = await loop.run_in_executor(None, _run_liveness_frame, body.image, engine)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if info is None:
        await write_audit_log(
            db, action="liveness_check", result="no_face",
            model=ctx["model"], latency_ms=int((time.monotonic() - t0) * 1000),
            ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        raise HTTPException(status_code=400, detail="Rasmda yuz topilmadi")

    if info["status"] in ("too_far", "too_close"):
        # Masofa noto'g'ri — spoof ball hisoblanmagan, baho yo'q
        return LivenessCheckResponse(
            live=False, score=0.0, threshold=spoof_thr,
            engine=engine, status=info["status"], phone=False, screen=False, det=None,
        )

    device = bool(info["phone"] or info.get("screen", False))
    score = float(info["score"])
    live = score >= spoof_thr and not device
    det = info.get("det") or {}

    # Snapshot: spoof/rad — HAR DOIM saqlanadi (qaysi rasm rad etilgani logda
    # ko'rinsin, hujum dalili). Live — faqat save_snapshots yoqiq bo'lsa.
    # Dekodlangan kadrdan saqlanadi — manbani qayta yuklamaydi (tez, ishonchli).
    snap_id = None
    if (not live) or ctx.get("save_snapshots", True):
        if info.get("img") is not None:
            snap_id = await _save_probe_snapshot_img(info["img"])
        else:
            snap_id = await _save_probe_snapshot(body.image)

    await write_audit_log(
        db, action="liveness_check",
        result="live" if live else "spoof",
        confidence=round(score, 4),
        model=ctx["model"], latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
        request_id=snap_id,
        error_msg=None if live else _spoof_det_str(det, "phone" if device else "texture"),
    )
    await db.commit()

    return LivenessCheckResponse(
        live=live, score=round(score, 4), threshold=spoof_thr,
        engine=str(det.get("engine") or engine), status="ok",
        phone=bool(info["phone"]), screen=bool(info.get("screen", False)),
        det=det, snapshot_id=snap_id,
    )


# ─── Identify 1:N ────────────────────────────────────────────

@router.post(
    "/identify",
    response_model=IdentifyResponse,
    summary="Yuzni aniqlash (1:N)",
    description=(
        "Bazadagi barcha shaxslar ichidan eng mos keluvchini topadi — **1:N identification**.\n\n"
        "- `top_k` — qaytariladigan maksimal natijalar soni (1–10)\n"
        "- `dept_slug` — faqat ma'lum bo'lim ichida qidirish (ixtiyoriy)\n"
        "- `found: false` + `face_detected: false` — rasmda yuz yo'q\n"
        "- `found: false` + `face_detected: true` — yuz bor, lekin bazada topilmadi\n\n"
        "**Adaptive learning** yoqilgan bo'lsa, muvaffaqiyatli tanilgan shaxs "
        "embeddingini yangi kadr bilan og'irlikli o'rtacha usulda yangilaydi."
    ),
    responses={
        **_COMMON_ERRORS,
    },
)
async def identify(
    body: IdentifyRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]

    result = await _extract_async(body.image)
    if result is None:
        await write_audit_log(
            db,
            action="identify", dept_slug=body.dept_slug,
            result="no_face", model=ctx["model"],
            latency_ms=int((time.monotonic() - t0) * 1000),
            ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        return IdentifyResponse(found=False, matches=[], face_detected=False, liveness_score=None)

    query_emb, _, _m = result

    # Anti-spoofing
    liveness_score = None
    if ctx["anti_spoofing"]:
        try:
            img = load_image_from_source(body.image)
            _det = score_spoof(img, _m["bbox"], ctx.get("spoof_engine", "ensemble"))
            liveness_score = _det["score"]
            print(f"[anti_spoof] engine={_det.get('engine')} fx={_det['facenox']} mv={_det['minivision']} "
                  f"flip={_det.get('flip')} score={liveness_score} ctx={_det['context_scale']}")
            is_live = liveness_score >= ctx.get("spoof_threshold", 0.5)
            if not is_live:
                _snap_id = await _save_probe_snapshot(body.image)  # spoof — har doim
                await write_audit_log(
                    db,
                    action="identify", dept_slug=body.dept_slug,
                    result="spoof", model=ctx["model"],
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
                    project_key=ctx["project_key"],
                    request_id=_snap_id,
                )
                await db.commit()
                raise HTTPException(status_code=403, detail="Soxta yuz aniqlandi")
        except HTTPException:
            raise
        except Exception as _spoof_err:
            # FAIL CLOSED — spoof tekshiruvi xato bersa o'tkazib yubormaymiz
            print(f"[anti_spoof] tekshiruv xatosi: {_spoof_err}")
            raise HTTPException(status_code=403, detail="Liveness tekshirib bo'lmadi")

    top_k = min(body.top_k, 10)
    emb_str = _vec_str(query_emb)

    # pgvector ANN qidirish — project-scoped
    proj_id = ctx["proj_id"]
    if body.dept_slug:
        rows = await db.execute(
            text(f'''
                WITH project_person_ids AS (
                    SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                    UNION
                    SELECT dp.person_id FROM division_persons dp
                    JOIN project_divisions pd ON pd.division_id = dp.division_id
                    WHERE pd.project_id = CAST(:proj_id AS uuid)
                )
                SELECT p.external_id, p.metadata,
                       1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
                FROM face_embeddings fe
                JOIN persons p ON p.id = fe.person_id
                JOIN division_persons dp ON dp.person_id = p.id
                JOIN divisions d ON d.id = dp.division_id
                WHERE d.slug = :dept
                AND p.id IN (SELECT person_id FROM project_person_ids)
                GROUP BY p.id, p.external_id, p.metadata
                ORDER BY MIN(fe.embedding <=> CAST(:vec AS vector))
                LIMIT :k
            '''),
            {"vec": emb_str, "dept": body.dept_slug, "k": top_k * 3, "proj_id": proj_id}
        )
    else:
        rows = await db.execute(
            text(f'''
                WITH project_person_ids AS (
                    SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                    UNION
                    SELECT dp.person_id FROM division_persons dp
                    JOIN project_divisions pd ON pd.division_id = dp.division_id
                    WHERE pd.project_id = CAST(:proj_id AS uuid)
                )
                SELECT p.external_id, p.metadata,
                       1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
                FROM face_embeddings fe
                JOIN persons p ON p.id = fe.person_id
                WHERE p.id IN (SELECT person_id FROM project_person_ids)
                GROUP BY p.id, p.external_id, p.metadata
                ORDER BY MIN(fe.embedding <=> CAST(:vec AS vector))
                LIMIT :k
            '''),
            {"vec": emb_str, "k": top_k * 3, "proj_id": proj_id}
        )

    scored = [(float(r.confidence), r.external_id, r.metadata) for r in rows.fetchall()]
    scored.sort(key=lambda x: x[0], reverse=True)

    matches = []
    top_person_id = None
    for conf, ext_id, meta in scored[:top_k]:
        if conf >= threshold:
            matches.append(IdentifyMatch(
                person_id=ext_id,
                confidence=round(conf, 4),
                metadata=meta or {},
            ))
            if top_person_id is None:
                top_person_id = ext_id

    found = len(matches) > 0

    # Adaptive learning: muvaffaqiyatli tanilganda embeddingni yangilash
    if found and ctx["adaptive_learning"] and top_person_id:
        try:
            w = ctx["adaptive_weight"]  # yangi embeddingga beriladigan og'irlik
            row_emb = await db.execute(
                text('''
                    SELECT fe.id, fe.embedding::text AS emb_text
                    FROM face_embeddings fe
                    JOIN persons p ON p.id = fe.person_id
                    WHERE p.external_id = :eid
                '''),
                {"eid": top_person_id}
            )
            emb_row = row_emb.fetchone()
            if emb_row:
                stored_vec = _parse_vec(emb_row.emb_text)
                # Weighted average: (1-w)*old + w*new, keyin normalizatsiya
                updated = (1 - w) * stored_vec + w * query_emb
                norm = float(np.linalg.norm(updated))
                if norm > 1e-8:
                    updated = updated / norm
                emb_str = "[" + ",".join(map(str, updated.tolist())) + "]"
                await db.execute(
                    text('UPDATE face_embeddings SET embedding = CAST(:emb AS vector) WHERE id = CAST(:fid AS uuid)'),
                    {"emb": emb_str, "fid": str(emb_row.id)}
                )
        except Exception:
            pass  # adaptive learning xatosi asosiy jarayonni to'xtatmasin

    # Yuborilgan rasm snapshot qilinadi (Logs modalida ko'rinishi uchun) —
    # save_snapshots sozlamasiga bo'ysunadi
    _snap_id = await _save_probe_snapshot(body.image) if ctx.get("save_snapshots", True) else None
    await write_audit_log(
        db,
        action="identify", person_id=top_person_id,
        dept_slug=body.dept_slug,
        result="found" if found else "not_found",
        confidence=matches[0].confidence if matches else None,
        model=ctx["model"],
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
        request_id=_snap_id,
    )
    await db.commit()

    if found:
        schedule_webhook(ctx["settings"], "face.identified", ctx["project_key"], {
            "found": True, "person_id": top_person_id,
            "confidence": matches[0].confidence if matches else None,
            "dept_slug": body.dept_slug, "liveness_score": liveness_score,
        })

    return IdentifyResponse(found=found, matches=matches, face_detected=True, liveness_score=liveness_score)


# ─── Person photos (barcha slotlar) ──────────────────────────

@router.get("/persons/{person_id}/photos", summary="Shaxs rasmlari (barcha slotlar)")
async def get_person_photos(
    person_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    # Admin JWT cookie yoki proj-* key — ikkalasi ham qabul qilinadi
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    per_id = await _resolve_person_scoped(db, ctx, person_id)
    if per_id is None:
        return []
    rows = (await db.execute(
        text('''SELECT photo_b64, quality, is_current, created_at
                 FROM person_photos WHERE person_id = CAST(:pid AS uuid)
                 ORDER BY created_at ASC'''),
        {"pid": str(per_id)}
    )).fetchall()
    return [
        {"slot": i + 1, "photo_b64": r.photo_b64, "quality": r.quality,
         "is_current": r.is_current, "created_at": str(r.created_at)}
        for i, r in enumerate(rows)
    ]


# ─── Person CRUD ─────────────────────────────────────────────

@router.get(
    "/persons",
    response_model=list[PersonOut],
    summary="Ro'yxatdagi shaxslar",
    description="Tashkilotdagi ro'yxatdan o'tgan shaxslarni qaytaradi (yangilik tartibi). `limit`/`offset` bilan sahifalash mumkin.",
)
async def list_persons(
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    search: Optional[str] = Query(None),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    proj_id = ctx["proj_id"]

    search_cond = ""
    params: dict = {"limit": limit, "offset": offset}
    if search:
        search_cond = "AND (p.external_id ILIKE :s OR p.metadata->>'name' ILIKE :s OR p.metadata->>'full_name' ILIKE :s)"
        params["s"] = f"%{search}%"

    if proj_id:
        params["proj_id"] = proj_id
        rows = await db.execute(text(f"""
            WITH project_person_ids AS (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
            SELECT p.id, p.external_id, p.metadata, p.created_at
            FROM persons p
            WHERE p.id IN (SELECT person_id FROM project_person_ids)
            {search_cond}
            ORDER BY p.created_at DESC
            LIMIT :limit OFFSET :offset
        """), params)
    else:
        # Admin — barcha hodimlar
        rows = await db.execute(text(f"""
            SELECT p.id, p.external_id, p.metadata, p.created_at
            FROM persons p
            WHERE 1=1
            {search_cond}
            ORDER BY p.created_at DESC
            LIMIT :limit OFFSET :offset
        """), params)
    return [
        PersonOut(id=r.id, external_id=r.external_id, metadata=r.metadata, created_at=r.created_at)
        for r in rows.fetchall()
    ]


DUPLICATES_MAX = 2000  # n² xotira uchun xavfsiz chegara

@router.get(
    "/persons/duplicates",
    summary="Takroriy yuzlarni topish",
    description=(
        "Bir xil yuz bilan turli `person_id` ostida ro'yxatdan o'tgan shaxslarni aniqlaydi. "
        "O'xshashlik tashkilot threshold qiymatidan yuqori bo'lsa takroriy deb hisoblanadi. "
        f"Eng ko'pi bilan {DUPLICATES_MAX} ta so'nggi shaxs tekshiriladi."
    ),
)
async def find_duplicate_faces(
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(DUPLICATES_MAX, ge=2, le=DUPLICATES_MAX),
):
    """Find persons with the same face registered under different names."""
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    threshold = ctx["threshold"]
    proj_id = ctx["proj_id"]

    if proj_id:
        rows = await db.execute(text('''
            WITH project_person_ids AS (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
            SELECT DISTINCT ON (p.id) p.external_id, fe.embedding::text AS emb_text
            FROM persons p
            JOIN face_embeddings fe ON fe.person_id = p.id
            WHERE p.id IN (SELECT person_id FROM project_person_ids)
            ORDER BY p.id, fe.quality DESC
            LIMIT :lim
        '''), {"lim": limit, "proj_id": proj_id})
    else:
        rows = await db.execute(text('''
            SELECT DISTINCT ON (p.id) p.external_id, fe.embedding::text AS emb_text
            FROM persons p
            JOIN face_embeddings fe ON fe.person_id = p.id
            ORDER BY p.id, fe.quality DESC
            LIMIT :lim
        '''), {"lim": limit})

    all_rows = rows.fetchall()
    if len(all_rows) < 2:
        return []

    ids   = [r.external_id for r in all_rows]
    mat   = np.array([_parse_vec(r.emb_text) for r in all_rows], dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms < 1e-8, 1.0, norms)
    mat   = mat / norms
    sim_matrix = mat @ mat.T

    duplicates = []
    n = len(ids)
    for i in range(n):
        for j in range(i + 1, n):
            sim = float(sim_matrix[i, j])
            if sim >= threshold:
                duplicates.append({"names": [ids[i], ids[j]], "similarity": round(sim, 4)})

    duplicates.sort(key=lambda x: x["similarity"], reverse=True)
    return duplicates


# ─── Persons count ────────────────────────────────────────────

@router.get(
    "/persons/count",
    summary="Shaxslar soni",
    description="Tashkilot/loyiha bazasidagi jami ro'yxatdan o'tgan shaxslar va vektorlar soni.",
    tags=["Face Core"],
    response_model=dict,
    openapi_extra={
        "responses": {
            "200": {
                "content": {
                    "application/json": {
                        "example": {
                            "persons": 124,
                            "vectors": 318,
                            "avg_quality": 0.7821,
                            "vectors_per_person": 2.56,
                        }
                    }
                }
            }
        }
    },
)
async def persons_count(
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    # Admin JWT cookie → hammasini ko'radi, proj-* key → faqat o'z loyihasini
    proj_id = None
    if x_api_key:
        ctx = await _get_context(db, x_api_key, request)
        proj_id = ctx["proj_id"]
    else:
        token = request.cookies.get("access_token")
        if not token:
            raise HTTPException(401, "Auth kerak")
        try:
            import jwt as _pyjwt
            _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        except Exception:
            raise HTTPException(401, "Token yaroqsiz")

    if proj_id:
        _PROJECT_CTE = """
            WITH project_person_ids AS (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
        """
        persons = (await db.execute(
            text(_PROJECT_CTE + " SELECT COUNT(*) FROM project_person_ids"),
            {"proj_id": proj_id}
        )).scalar()
        vectors = (await db.execute(
            text(_PROJECT_CTE + """
                SELECT COUNT(*) FROM face_embeddings fe
                WHERE fe.person_id IN (SELECT person_id FROM project_person_ids)
            """),
            {"proj_id": proj_id}
        )).scalar()
        avg_q = (await db.execute(
            text(_PROJECT_CTE + """
                SELECT AVG(fe.quality) FROM face_embeddings fe
                WHERE fe.person_id IN (SELECT person_id FROM project_person_ids)
            """),
            {"proj_id": proj_id}
        )).scalar()
    else:
        # Admin — barcha hodimlar
        persons = (await db.execute(text("SELECT COUNT(*) FROM persons"))).scalar()
        vectors = (await db.execute(text("SELECT COUNT(*) FROM face_embeddings"))).scalar()
        avg_q = (await db.execute(text("SELECT AVG(quality) FROM face_embeddings"))).scalar()

    persons = persons or 0
    vectors = vectors or 0
    return {
        "persons": persons,
        "vectors": vectors,
        "avg_quality": round(float(avg_q), 4) if avg_q else 0.0,
        "vectors_per_person": round(vectors / (persons or 1), 2),
    }


# ─── Vectors count ────────────────────────────────────────────

@router.get(
    "/vectors/count",
    summary="Vektorlar soni",
    description=(
        "Bazadagi jami yuz vektorlari soni va sifat statistikasi.\n\n"
        "Bir shaxs bir nechta vektorda saqlanishi mumkin — bu aniqlikni oshiradi."
    ),
    tags=["Face Core"],
    response_model=dict,
    openapi_extra={
        "responses": {
            "200": {
                "content": {
                    "application/json": {
                        "example": {
                            "total": 318,
                            "high_quality": 210,
                            "low_quality": 42,
                            "avg_quality": 0.7821,
                            "max_quality": 0.9914,
                            "min_quality": 0.3102,
                        }
                    }
                }
            }
        }
    },
)
async def vectors_count(
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    proj_id = None
    if x_api_key:
        ctx = await _get_context(db, x_api_key, request)
        proj_id = ctx["proj_id"]
    else:
        token = request.cookies.get("access_token")
        if not token:
            raise HTTPException(401, "Auth kerak")
        try:
            import jwt as _pyjwt
            _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        except Exception:
            raise HTTPException(401, "Token yaroqsiz")

    if proj_id:
        row = (await db.execute(text('''
            SELECT COUNT(*) AS total,
                   AVG(fe.quality) AS avg_q,
                   MAX(fe.quality) AS max_q,
                   MIN(fe.quality) AS min_q,
                   COUNT(*) FILTER (WHERE fe.quality >= 0.7) AS high_quality,
                   COUNT(*) FILTER (WHERE fe.quality < 0.5)  AS low_quality
            FROM face_embeddings fe
            WHERE fe.person_id IN (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
        '''), {"proj_id": proj_id})).fetchone()
    else:
        row = (await db.execute(text('''
            SELECT COUNT(*) AS total,
                   AVG(quality) AS avg_q,
                   MAX(quality) AS max_q,
                   MIN(quality) AS min_q,
                   COUNT(*) FILTER (WHERE quality >= 0.7) AS high_quality,
                   COUNT(*) FILTER (WHERE quality < 0.5)  AS low_quality
            FROM face_embeddings
        '''))).fetchone()

    return {
        "total": row.total or 0,
        "high_quality": row.high_quality or 0,
        "low_quality": row.low_quality or 0,
        "avg_quality": round(float(row.avg_q), 4) if row.avg_q else 0.0,
        "max_quality": round(float(row.max_q), 4) if row.max_q else 0.0,
        "min_quality": round(float(row.min_q), 4) if row.min_q else 0.0,
    }


# ─── Single person detail ─────────────────────────────────────

@router.get(
    "/persons/{person_id}",
    summary="Bitta shaxs ma'lumotlari",
    description=(
        "Shaxsning metadatasi va uning barcha yuz vektorlari haqida statistika.\n\n"
        "- `vectors.count` — shaxsning bazadagi vektor soni\n"
        "- `vectors.avg_quality` — o'rtacha sifat (0.0 – 1.0)\n"
        "- `vectors.max_quality` — eng sifatli vektor balli"
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={
        404: {"description": "Shaxs topilmadi", "content": _ERR("Shaxs topilmadi")},
        401: _COMMON_ERRORS[401],
    },
    openapi_extra={
        "responses": {
            "200": {
                "content": {
                    "application/json": {
                        "example": {
                            "person_id": "EMP-001",
                            "metadata": {"name": "Ali Valiyev", "department": "IT"},
                            "created_at": "2026-03-30T06:38:47Z",
                            "vectors": {
                                "count": 3,
                                "avg_quality": 0.7821,
                                "max_quality": 0.9102,
                            },
                        }
                    }
                }
            }
        }
    },
)
async def get_person(
    person_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    per_id = await _resolve_person_scoped(db, ctx, person_id)
    if per_id is None:
        raise HTTPException(status_code=404, detail="Shaxs topilmadi")

    person = (await db.execute(
        text('SELECT id, external_id, metadata, created_at FROM persons WHERE id = :pid'),
        {"pid": per_id}
    )).fetchone()

    vec_row = (await db.execute(
        text('''
            SELECT COUNT(*) AS cnt, AVG(quality) AS avg_q, MAX(quality) AS max_q
            FROM face_embeddings
            WHERE person_id = :pid
        '''),
        {"pid": person.id}
    )).fetchone()

    return {
        "person_id": person.external_id,
        "metadata": person.metadata or {},
        "created_at": person.created_at,
        "vectors": {
            "count": vec_row.cnt or 0,
            "avg_quality": round(float(vec_row.avg_q), 4) if vec_row.avg_q else 0.0,
            "max_quality": round(float(vec_row.max_q), 4) if vec_row.max_q else 0.0,
        },
    }


# ─── Person vectors list ──────────────────────────────────────

@router.get(
    "/persons/{person_id}/vectors",
    summary="Shaxsning yuz vektorlari ro'yxati",
    description=(
        "Shaxsning bazadagi barcha yuz vektorlari ro'yxati.\n\n"
        "Embedding ma'lumotlari qaytarilmaydi (hajmi juda katta) — faqat metadatasi:\n"
        "- `id` — vektor UUID (o'chirish uchun ishlatiladi)\n"
        "- `quality` — yuz sifati (0.0 – 1.0; ≥ 0.7 yaxshi)\n"
        "- `quality_label` — `yuqori` / `o'rta` / `past`\n"
        "- `created_at` — qachon qo'shilgan\n\n"
        "Sifatsiz vektorlarni `DELETE /persons/{person_id}/vectors/{vector_id}` orqali o'chirish mumkin."
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={
        404: {"description": "Shaxs topilmadi", "content": _ERR("Shaxs topilmadi")},
        401: _COMMON_ERRORS[401],
    },
    openapi_extra={
        "responses": {
            "200": {
                "content": {
                    "application/json": {
                        "example": {
                            "person_id": "EMP-001",
                            "count": 3,
                            "vectors": [
                                {"id": "uuid-1", "quality": 0.8914, "quality_label": "yuqori", "created_at": "2026-03-30T10:00:00Z"},
                                {"id": "uuid-2", "quality": 0.6120, "quality_label": "o'rta",  "created_at": "2026-03-29T08:00:00Z"},
                                {"id": "uuid-3", "quality": 0.3201, "quality_label": "past",   "created_at": "2026-03-28T07:00:00Z"},
                            ],
                        }
                    }
                }
            }
        }
    },
)
async def get_person_vectors(
    person_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    per_id = await _resolve_person_scoped(db, ctx, person_id)
    if per_id is None:
        raise HTTPException(status_code=404, detail="Shaxs topilmadi")

    vecs = (await db.execute(
        text('''
            SELECT id, quality, created_at
            FROM face_embeddings
            WHERE person_id = :pid
            ORDER BY quality DESC
        '''),
        {"pid": per_id}
    )).fetchall()

    return {
        "person_id": person_id,
        "count": len(vecs),
        "vectors": [
            {
                "id": str(v.id),
                "quality": round(float(v.quality), 4),
                "quality_label": "yuqori" if v.quality >= 0.7 else ("o'rta" if v.quality >= 0.5 else "past"),
                "created_at": v.created_at,
            }
            for v in vecs
        ],
    }


# ─── Compare faces (DB siz) ──────────────────────────────────

@router.post(
    "/compare",
    summary="Ikki yuzni solishtirish (1:1)",
    description=(
        "Ikkita rasmdan yuzlarni ajratib, o'xshashligini hisoblaydi.\n\n"
        "**Bazaga murojaat qilmaydi** — faqat ikkita rasm taqqoslanadi.\n\n"
        "- `similarity` — cosine o'xshashlik (-1.0 dan 1.0 gacha)\n"
        "- `confidence` — foiz shaklida (0–100)\n"
        "- `same_person` — threshold dan o'tsa `true`"
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={
        400: {"description": "Rasmda yuz topilmadi", "content": _ERR("Rasmda yuz topilmadi")},
        401: _COMMON_ERRORS[401],
    },
)
async def compare_faces(
    body: dict,
    request: Request,
    background_tasks: BackgroundTasks,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]

    image1 = body.get("image1")
    image2 = body.get("image2")
    if not image1 or not image2:
        raise HTTPException(400, "image1 va image2 majburiy")

    # Rasmlar BIR marta yuklab dekodlanadi — snapshot ham shu arraylardan
    # saqlanadi (URL manbani fonda qayta fetch qilish sekin/yiqilar edi,
    # natijada logda request_id bo'lib snapshot bo'lmasdi → 404).
    from app.core.face_engine import extract_embedding_img
    img1_arr = load_image_from_source(image1)
    img2_arr = load_image_from_source(image2)
    r1 = extract_embedding_img(img1_arr)
    r2 = extract_embedding_img(img2_arr)

    if r1 is None:
        raise HTTPException(400, "image1 da yuz topilmadi")
    if r2 is None:
        raise HTTPException(400, "image2 da yuz topilmadi")

    emb1, q1, _, img1_arr = r1
    emb2, q2, _, img2_arr = r2
    person_id = body.get("person_id") or None

    # ── Sof 1:1 solishtirish (stateless, DB'ga murojaat qilinmaydi) ──
    final_similarity = float(cosine_similarity(emb1, emb2))
    same = final_similarity >= threshold
    confidence = round((final_similarity + 1) / 2 * 100, 2)
    live_quality = round(float(q2), 4)

    print(f"[compare] {'MOS' if same else 'MOS EMAS'}: person='{person_id}', "
          f"similarity={final_similarity:.4f} threshold={threshold}")

    import uuid as _uuid2c, base64 as _b64c
    snap_id = str(_uuid2c.uuid4())

    # ── Audit log (sinxron) ──────────────────────────────────────
    await write_audit_log(
        db,
        action="compare",
        person_id=person_id,
        result="match" if same else "no_match",
        confidence=round(final_similarity, 4),
        model=ctx.get("model"),
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx.get("project_key"),
        request_id=snap_id,
    )
    await db.commit()

    # ── Orqa fon: faqat snapshot fayllarini saqlash (log sahifasi uchun) ──
    # 1:1 tekshiruv stateless — persons/face_embeddings/person_photos ga
    # hech narsa yozilmaydi, faqat log sahifasi uchun rasm fayllari saqlanadi.
    async def _bg_work():
        try:
            # Snapshot allaqachon dekodlangan arraylardan yoziladi — manba
            # URL bo'lsa uni QAYTA yuklamaymiz (ikkinchi fetch sekin/yiqilib,
            # logda request_id bo'lib snapshot yo'q holatga olib kelardi).
            import cv2 as _cvbg, os as _osbg
            _SNAP_DIR = "/app/snapshots"
            _osbg.makedirs(_SNAP_DIR, exist_ok=True)

            def _save_arr_bg(arr, fname: str) -> str:
                ok, buf = _cvbg.imencode(".jpg", arr, [int(_cvbg.IMWRITE_JPEG_QUALITY), 90])
                if not ok:
                    raise ValueError(f"jpg encode xato: {fname}")
                with open(f"{_SNAP_DIR}/{fname}", "wb") as _f:
                    _f.write(buf.tobytes())
                return f"/snapshots/{fname}"

            ref_path  = _save_arr_bg(img1_arr, f"{snap_id}_ref.jpg")
            live_path = _save_arr_bg(img2_arr, f"{snap_id}_live.jpg")

            async with AsyncSessionLocal() as bg_db:
                await bg_db.execute(
                    text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) "
                         "VALUES (CAST(:rid AS uuid), :r, :l)"),
                    {"rid": snap_id, "r": ref_path, "l": live_path}
                )
                await bg_db.commit()
        except Exception as e:
            print(f"[compare] bg_work xato: {e}")

    background_tasks.add_task(_bg_work)

    return {
        "same_person": same,
        "similarity": round(final_similarity, 4),
        "confidence": confidence,
        "threshold": threshold,
        "image1_quality": round(float(q1), 4),
        "image2_quality": live_quality,
        "snapshot_id": snap_id,
    }


@router.get("/compare/snapshot/{snapshot_id}", summary="Compare snapshot rasmlarini olish")
async def get_compare_snapshot(
    snapshot_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    # Admin JWT cookie yoki proj-* key — ikkalasi ham qabul qilinadi
    if x_api_key:
        await _get_context(db, x_api_key, request)
    else:
        token = request.cookies.get("access_token")
        if not token:
            raise HTTPException(401, "Auth kerak")
        try:
            import jwt as _pyjwt
            _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        except Exception:
            raise HTTPException(401, "Token yaroqsiz")
    row = (await db.execute(
        text("SELECT ref_photo, live_photo FROM compare_snapshots WHERE request_id = CAST(:rid AS uuid)"),
        {"rid": snapshot_id}
    )).fetchone()
    if not row:
        raise HTTPException(404, "Snapshot topilmadi")

    def _to_url(val: str) -> str:
        """Fayl yo'li yoki base64 → frontend uchun URL/data-uri"""
        if not val:
            return ""
        if val.startswith("/snapshots/"):
            return "/api" + val      # /api/snapshots/UUID_ref.jpg
        return val                   # eski base64 yozuvlar uchun

    return {
        "ref_photo":  _to_url(row.ref_photo),
        "live_photo": _to_url(row.live_photo),
    }


@router.post(
    "/compare/batch",
    summary="Bir yuzni bir nechta rasm bilan solishtirish",
    description=(
        "Bitta jonli rasmni **maksimal 10 ta** saqlangan rasm bilan taqqoslaydi.\n\n"
        "**Bazaga murojaat qilmaydi** — faqat berilgan rasmlar taqqoslanadi.\n\n"
        "- `best_match` — eng yuqori o'xshashlik\n"
        "- `all_results` — barcha natijalar (yuqoridan pastga tartiblangan)"
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={
        400: {"description": "Rasmda yuz topilmadi", "content": _ERR("Rasmda yuz topilmadi")},
        401: _COMMON_ERRORS[401],
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "live_image": "data:image/jpeg;base64,/9j/...",
                        "stored_images": [
                            {"id": "emp_001", "image": "data:image/jpeg;base64,/9j/..."},
                            {"id": "emp_002", "image": "data:image/jpeg;base64,/9j/..."},
                        ]
                    }
                }
            }
        }
    },
)
async def compare_faces_batch(
    body: dict,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]

    live_image = body.get("live_image")
    stored_images = body.get("stored_images", [])

    if not live_image:
        raise HTTPException(400, "live_image majburiy")
    if not stored_images or not isinstance(stored_images, list):
        raise HTTPException(400, "stored_images (array) majburiy")
    if len(stored_images) > 10:
        raise HTTPException(400, "Maksimal 10 ta rasm taqqoslanadi")

    live_result = extract_embedding(live_image)
    if live_result is None:
        raise HTTPException(400, "live_image da yuz topilmadi")
    live_emb = live_result[0]

    results = []
    for idx, item in enumerate(stored_images):
        image_id = item.get("id", f"image_{idx}")
        img_data = item.get("image")
        if not img_data:
            results.append({"id": image_id, "error": "image yo'q", "similarity": -1, "confidence": 0, "same_person": False})
            continue
        r = extract_embedding(img_data)
        if r is None:
            results.append({"id": image_id, "error": "yuz topilmadi", "similarity": -1, "confidence": 0, "same_person": False})
            continue
        sim = float(cosine_similarity(live_emb, r[0]))
        results.append({
            "id": image_id,
            "similarity": round(sim, 4),
            "confidence": round((sim + 1) / 2 * 100, 2),
            "same_person": sim >= threshold,
        })

    valid = [r for r in results if "error" not in r]
    if not valid:
        raise HTTPException(400, "Birorta rasmdan ham yuz topilmadi")

    best = max(valid, key=lambda x: x["similarity"])
    results.sort(key=lambda x: x.get("similarity", -1), reverse=True)

    return {
        "best_match": best,
        "all_results": results,
        "threshold": threshold,
        "total_compared": len(valid),
        "total_submitted": len(stored_images),
    }


# ─── Identify batch ──────────────────────────────────────────

@router.post(
    "/identify/batch",
    summary="Ko'p rasmni bir vaqtda aniqlash (1:N batch)",
    description=(
        "Bir so'rovda **maksimal 20 ta** rasmni bazadan aniqlaydi.\n\n"
        "Har bir rasm mustaqil ishlanadi. Natijalar `id` bo'yicha qaytariladi.\n\n"
        "Kamera kadrlarini yoki bir necha odamni bir vaqtda tekshirish uchun qulay."
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={401: _COMMON_ERRORS[401], 429: _COMMON_ERRORS[429]},
)
async def identify_batch(
    body: dict,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]
    proj_id = ctx["proj_id"]

    images = body.get("images", [])
    top_k = min(int(body.get("top_k", 1)), 10)

    if not images or not isinstance(images, list):
        raise HTTPException(400, "images (array) majburiy")
    if len(images) > 20:
        raise HTTPException(400, "Maksimal 20 ta rasm bir so'rovda")

    loop = asyncio.get_event_loop()

    # Barcha rasmlardan embeddinglarni parallel ravishda chiqaramiz
    img_items = [(item.get("id", f"frame_{i}"), item.get("image")) for i, item in enumerate(images)]
    emb_tasks = [
        loop.run_in_executor(None, extract_embedding, img_data) if img_data else asyncio.sleep(0, result=None)
        for _, img_data in img_items
    ]
    emb_results = await asyncio.gather(*emb_tasks)

    results = []
    for (item_id, img_data), emb_result in zip(img_items, emb_results):
        if not img_data:
            results.append({"id": item_id, "found": False, "face_detected": False, "error": "image yo'q"})
            continue
        if emb_result is None:
            results.append({"id": item_id, "found": False, "face_detected": False})
            continue

        query_emb = emb_result[0]
        emb_str = _vec_str(query_emb)

        ann_rows = (await db.execute(text('''
            WITH project_person_ids AS (
                SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                UNION
                SELECT dp.person_id FROM division_persons dp
                JOIN project_divisions pd ON pd.division_id = dp.division_id
                WHERE pd.project_id = CAST(:proj_id AS uuid)
            )
            SELECT p.external_id, p.metadata,
                   1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
            FROM face_embeddings fe
            JOIN persons p ON p.id = fe.person_id
            WHERE p.id IN (SELECT person_id FROM project_person_ids)
            GROUP BY p.id, p.external_id, p.metadata
            ORDER BY MIN(fe.embedding <=> CAST(:vec AS vector))
            LIMIT :k
        '''), {"vec": emb_str, "k": top_k * 3, "proj_id": proj_id})).fetchall()

        matches = [
            {"person_id": r.external_id, "confidence": round(float(r.confidence), 4), "metadata": r.metadata or {}}
            for r in ann_rows if float(r.confidence) >= threshold
        ][:top_k]
        results.append({
            "id": item_id,
            "found": len(matches) > 0,
            "face_detected": True,
            "matches": matches,
        })

    await db.commit()
    return {
        "results": results,
        "total": len(results),
        "found": sum(1 for r in results if r.get("found")),
    }


# ─── Compare via file upload ──────────────────────────────────

@router.post(
    "/compare/upload",
    summary="Ikki yuzni fayl orqali solishtirish",
    description=(
        "Ikkita rasm faylini yuklash orqali o'xshashlikni hisoblaydi.\n\n"
        "`multipart/form-data`: `file1` va `file2` maydonlari."
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={400: {"description": "Yuz topilmadi"}, 401: _COMMON_ERRORS[401]},
)
async def compare_faces_upload(
    request: Request,
    file1: UploadFile = File(...),
    file2: UploadFile = File(...),
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key, request)
    threshold = ctx["threshold"]

    async def _read(f: UploadFile) -> str:
        data = await f.read()
        import base64
        return "data:image/jpeg;base64," + base64.b64encode(data).decode()

    b64_1 = await _read(file1)
    b64_2 = await _read(file2)

    loop = asyncio.get_event_loop()
    r1, r2 = await asyncio.gather(
        loop.run_in_executor(None, extract_embedding, b64_1),
        loop.run_in_executor(None, extract_embedding, b64_2),
    )

    if r1 is None:
        raise HTTPException(400, "file1 da yuz topilmadi")
    if r2 is None:
        raise HTTPException(400, "file2 da yuz topilmadi")

    sim = float(cosine_similarity(r1[0], r2[0]))
    return {
        "same_person": sim >= threshold,
        "similarity": round(sim, 4),
        "confidence": round((sim + 1) / 2 * 100, 2),
        "threshold": threshold,
        "image1_quality": round(float(r1[1]), 4),
        "image2_quality": round(float(r2[1]), 4),
    }


# ─── Emotion helpers ──────────────────────────────────────────

def _analyze_emotion(img_bytes: bytes) -> dict:
    """Rasmdan his-tuyg'ularni aniqlash (DeepFace)."""
    from deepface import DeepFace
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        tmp.write(img_bytes)
        tmp_path = tmp.name
    try:
        result = DeepFace.analyze(img_path=tmp_path, actions=["emotion"], enforce_detection=False)
        r = result[0] if isinstance(result, list) else result
        emotions = {k: round(float(v), 2) for k, v in r["emotion"].items()}
        dominant = max(emotions, key=emotions.get)
        neutral_val = emotions.get("neutral", 0)
        if dominant in ("sad", "angry") and abs(emotions[dominant] - neutral_val) < 20:
            dominant = "neutral"
        return {"dominant_emotion": dominant, "emotions": emotions}
    finally:
        os.remove(tmp_path)


# ─── Emotion analysis ─────────────────────────────────────────

@router.post(
    "/analyze/emotion",
    summary="Yuzdan his-tuyg'ularni aniqlash",
    description=(
        "Rasmdan his-tuyg'ularni aniqlaydi (DeepFace modeli).\n\n"
        "**Qaytariladigan his-tuyg'ular:** angry, disgust, fear, happy, sad, surprise, neutral\n\n"
        "- `dominant_emotion` — eng kuchli his-tuyg'u\n"
        "- `emotions` — barcha his-tuyg'ular foizda"
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={400: {"description": "Rasm noto'g'ri"}, 401: _COMMON_ERRORS[401]},
    openapi_extra={
        "responses": {
            "200": {"content": {"application/json": {"example": {
                "dominant_emotion": "happy",
                "emotions": {"angry": 0.5, "disgust": 0.1, "fear": 0.2, "happy": 85.3, "sad": 1.2, "surprise": 3.4, "neutral": 9.3}
            }}}}
        }
    },
)
async def analyze_emotion(
    body: dict,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    await _get_context(db, x_api_key, request)
    image = body.get("image")
    if not image:
        raise HTTPException(400, "image majburiy (base64 yoki URL)")

    try:
        img = load_image_from_source(image)
    except Exception:
        raise HTTPException(400, "Rasm yuklanmadi")

    import cv2, numpy as np
    _, buf = cv2.imencode(".jpg", np.array(img)[:, :, ::-1])
    return _analyze_emotion(buf.tobytes())


@router.post(
    "/analyze/emotion/upload",
    summary="Yuzdan his-tuyg'ularni aniqlash (fayl)",
    description="Yuklangan rasm fayli orqali his-tuyg'ularni aniqlaydi.",
    tags=["Face Core"],
    response_model=dict,
    responses={400: {"description": "Rasm noto'g'ri"}, 401: _COMMON_ERRORS[401]},
)
async def analyze_emotion_upload(
    request: Request,
    file: UploadFile = File(...),
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    await _get_context(db, x_api_key, request)
    data = await file.read()
    if not data:
        raise HTTPException(400, "Fayl bo'sh")
    return _analyze_emotion(data)


# ─── Face inspect ─────────────────────────────────────────────

async def _face_inspect_logic(image_bytes: bytes, ctx: dict, db: AsyncSession) -> dict:
    """Yuz aniqlash + identifikatsiya + his-tuyg'u tahlili."""
    import base64
    b64 = "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode()
    threshold = ctx["threshold"]
    proj_id = ctx["proj_id"]

    r = await _extract_async(b64)
    if r is None:
        return {"face_detected": False, "recognized": False, "emotion": _analyze_emotion(image_bytes)}

    query_emb = r[0]
    quality = round(float(r[1]), 4)
    emb_str = _vec_str(query_emb)

    # pgvector ANN qidirish — project-scoped
    top_row = (await db.execute(text('''
        WITH project_person_ids AS (
            SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
            UNION
            SELECT dp.person_id FROM division_persons dp
            JOIN project_divisions pd ON pd.division_id = dp.division_id
            WHERE pd.project_id = CAST(:proj_id AS uuid)
        )
        SELECT p.external_id, p.metadata,
               1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
        FROM face_embeddings fe
        JOIN persons p ON p.id = fe.person_id
        WHERE p.id IN (SELECT person_id FROM project_person_ids)
        GROUP BY p.id, p.external_id, p.metadata
        ORDER BY MIN(fe.embedding <=> CAST(:vec AS vector))
        LIMIT 1
    '''), {"vec": emb_str, "proj_id": proj_id})).fetchone()

    best_id = top_row.external_id if top_row else None
    best_conf = float(top_row.confidence) if top_row else -1.0
    best_meta = (top_row.metadata or {}) if top_row else {}

    result: dict = {"face_detected": True, "face_quality": quality}
    if best_id and best_conf >= threshold:
        result.update({"recognized": True, "person_id": best_id,
                        "confidence": round(best_conf, 4), "metadata": best_meta})
    else:
        result["recognized"] = False

    result["emotion"] = _analyze_emotion(image_bytes)
    return result


@router.post(
    "/face-inspect",
    summary="To'liq yuz tahlili (aniqlash + tanish + his-tuyg'u)",
    description=(
        "Bitta so'rovda:\n"
        "1. **Yuz aniqlash** — rasmda yuz bormi?\n"
        "2. **Identifikatsiya** — bu kim? (bazadan qidiradi)\n"
        "3. **His-tuyg'u tahlili** — qanday kayfiyatda?\n\n"
        "Agar yuz topilmasa, faqat `face_detected: false` qaytadi."
    ),
    tags=["Face Core"],
    response_model=dict,
    responses={400: {"description": "Rasm noto'g'ri"}, 401: _COMMON_ERRORS[401]},
    openapi_extra={
        "responses": {
            "200": {"content": {"application/json": {"example": {
                "face_detected": True, "face_quality": 0.8734,
                "recognized": True, "person_id": "EMP-001",
                "confidence": 0.912, "metadata": {"name": "Ali Valiyev"},
                "emotion": {"dominant_emotion": "neutral", "emotions": {"happy": 12.3, "neutral": 78.5}}
            }}}}
        }
    },
)
async def face_inspect(
    body: dict,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key, request)
    image = body.get("image")
    if not image:
        raise HTTPException(400, "image majburiy (base64 yoki URL)")
    try:
        img = load_image_from_source(image)
    except Exception:
        raise HTTPException(400, "Rasm yuklanmadi")
    import cv2, numpy as np
    _, buf = cv2.imencode(".jpg", np.array(img)[:, :, ::-1])
    return await _face_inspect_logic(buf.tobytes(), ctx, db)


@router.post(
    "/face-inspect/upload",
    summary="To'liq yuz tahlili (fayl orqali)",
    description="Yuklangan rasm fayli orqali yuz aniqlash + identifikatsiya + his-tuyg'u tahlili.",
    tags=["Face Core"],
    response_model=dict,
    responses={400: {"description": "Rasm noto'g'ri"}, 401: _COMMON_ERRORS[401]},
)
async def face_inspect_upload(
    request: Request,
    file: UploadFile = File(...),
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key, request)
    data = await file.read()
    if not data:
        raise HTTPException(400, "Fayl bo'sh")
    return await _face_inspect_logic(data, ctx, db)


# ─── Delete single vector ─────────────────────────────────────

@router.delete(
    "/persons/{person_id}/vectors/{vector_id}",
    status_code=200,
    summary="Bitta yuz vektorini o'chirish",
    description=(
        "Shaxsning ma'lum bir yuz vektorini o'chiradi — shaxsning o'zi saqlanib qoladi.\n\n"
        "Sifatsiz yoki noto'g'ri vektor bo'lsa faqat shu vektornigina olib tashlash uchun ishlatiladi.\n\n"
        "> **Diqqat:** Shaxsning oxirgi vektori o'chirilsa, keyingi `identify/verify` topilmaydi."
    ),
    tags=["Face Core"],
    responses={
        404: {"description": "Shaxs yoki vektor topilmadi", "content": _ERR("Vektor topilmadi")},
        401: _COMMON_ERRORS[401],
    },
)
async def delete_person_vector(
    person_id: str,
    vector_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    per_id = await _resolve_person_scoped(db, ctx, person_id)
    if per_id is None:
        raise HTTPException(status_code=404, detail="Shaxs topilmadi")

    result = await db.execute(
        text('''
            DELETE FROM face_embeddings
            WHERE id = CAST(:vid AS uuid) AND person_id = :pid
            RETURNING id
        '''),
        {"vid": vector_id, "pid": per_id}
    )
    deleted = result.fetchone()
    if not deleted:
        raise HTTPException(status_code=404, detail="Vektor topilmadi yoki boshqa shaxsga tegishli")

    remaining = (await db.execute(
        text('SELECT COUNT(*) FROM face_embeddings WHERE person_id = :pid'),
        {"pid": per_id}
    )).scalar()

    await db.commit()
    return {
        "deleted": True,
        "vector_id": vector_id,
        "person_id": person_id,
        "vectors_remaining": remaining,
    }


@router.delete(
    "/persons/{person_id}",
    status_code=204,
    summary="Shaxsni o'chirish",
    description="Berilgan `person_id` ga mos shaxsni va uning embedding ma'lumotlarini bazadan o'chiradi.",
)
async def delete_person(
    person_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    proj_id = ctx["proj_id"]

    # Look up the person
    person_row = (await db.execute(
        text('SELECT id FROM persons WHERE external_id = :eid'),
        {"eid": person_id}
    )).fetchone()

    if not person_row:
        raise HTTPException(status_code=404, detail="Shaxs topilmadi")

    pid = str(person_row.id)

    if not proj_id:
        # Admin — to'liq o'chirish
        await db.execute(
            text('DELETE FROM persons WHERE external_id = :eid'),
            {"eid": person_id}
        )
        await db.commit()
        return

    # Proj-key — faqat loyihadan olib tashlash
    await db.execute(
        text('''DELETE FROM project_persons
                  WHERE person_id = CAST(:pid AS uuid)
                    AND project_id = CAST(:proj_id AS uuid)'''),
        {"pid": pid, "proj_id": proj_id}
    )
    await db.execute(
        text('''DELETE FROM division_persons
                  WHERE person_id = CAST(:pid AS uuid)
                    AND division_id IN (
                      SELECT division_id FROM project_divisions
                      WHERE project_id = CAST(:proj_id AS uuid)
                    )'''),
        {"pid": pid, "proj_id": proj_id}
    )

    # Agar hech qaysi loyihada qolmasa → bazadan o'chir
    direct_links = (await db.execute(
        text('SELECT COUNT(*) FROM project_persons WHERE person_id = CAST(:pid AS uuid)'),
        {"pid": pid}
    )).scalar() or 0

    div_links = (await db.execute(
        text('''SELECT COUNT(*) FROM division_persons dp
                  JOIN project_divisions pd ON pd.division_id = dp.division_id
                  WHERE dp.person_id = CAST(:pid AS uuid)'''),
        {"pid": pid}
    )).scalar() or 0

    if direct_links == 0 and div_links == 0:
        await db.execute(
            text('DELETE FROM persons WHERE external_id = :eid'),
            {"eid": person_id}
        )

    await db.commit()


# ─── Live photo: 3-slot tizimi ────────────────────────────────
#
# Slot 1 (original) — enrollment rasmi, hech qachon o'zgarmas
# Slot 2 (reference) — Jonli 1:1 da yuborilgan rasm, har safar yangilanadi
# Slot 3 (live)      — kamera live-tasdiqlangan rasm, faqat sifat yaxshiroq bo'lsa yangilanadi
#
# Input: { ref_photo_b64: str, live_photo_b64: str }

async def _upsert_photo_slot(
    db, per_id: str,
    slot_index: int, photo_b64: str, quality: float, emb, emb_str: str,
    existing_photos, existing_embs,
    person_ext_id: str = "",
):
    """slot_index: 1 = ref (index 1), 2 = live (index 2)"""
    # ── Photo slot ──
    photo_url = _save_photo_file(photo_b64, person_ext_id or per_id)
    if len(existing_photos) > slot_index:
        # Mavjud slotni yangilash
        await db.execute(
            text('UPDATE person_photos SET photo_b64=:ph, quality=:q WHERE id=CAST(:id AS uuid)'),
            {"ph": photo_url, "q": quality, "id": str(existing_photos[slot_index].id)}
        )
    else:
        # Yangi slot qo'shish
        await db.execute(
            text('''INSERT INTO person_photos (person_id, photo_b64, is_current, quality)
                     VALUES (CAST(:pid AS uuid), :ph, FALSE, :q)'''),
            {"pid": per_id, "ph": photo_url, "q": quality}
        )

    # ── Embedding slot ──
    if len(existing_embs) > slot_index:
        await db.execute(
            text('UPDATE face_embeddings SET embedding=CAST(:emb AS vector), quality=:q WHERE id=CAST(:id AS uuid)'),
            {"emb": emb_str, "q": quality, "id": str(existing_embs[slot_index].id)}
        )
    else:
        await db.execute(
            text('''INSERT INTO face_embeddings (person_id, embedding, quality)
                     VALUES (CAST(:pid AS uuid), CAST(:emb AS vector), :q)'''),
            {"pid": per_id, "emb": emb_str, "q": quality}
        )


@router.post(
    "/persons/{person_id}/live-photo",
    summary="Liveness tasdiqlangan rasmni saqlash (3-slot tizimi)",
)
async def add_live_photo(
    person_id: str,
    request: Request,
    body: dict = Body(...),
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    threshold = ctx["threshold"]
    ref_photo_b64  = body.get("ref_photo_b64", "")   # slot 2: uploaded reference
    live_photo_b64 = body.get("live_photo_b64", "")  # slot 3: camera capture

    per_id = await _resolve_person_scoped(db, ctx, person_id)
    if per_id is None:
        print(f"[live-photo] '{person_id}' bu loyihada topilmadi — slot yangilanmadi")
        return {"saved": False, "reason": "not_in_db", "slot2_updated": False, "slot3_updated": False, "db_conf": 0}
    pid = str(per_id)

    loop = asyncio.get_event_loop()

    # Mavjud foto va embeddinglarni olish (created_at ASC → slot tartibida)
    existing_photos = (await db.execute(
        text('SELECT id, quality FROM person_photos WHERE person_id=CAST(:pid AS uuid) ORDER BY created_at ASC'),
        {"pid": pid}
    )).fetchall()
    existing_embs = (await db.execute(
        text('SELECT id, quality, embedding::text AS emb_text FROM face_embeddings WHERE person_id=CAST(:pid AS uuid) ORDER BY created_at ASC'),
        {"pid": pid}
    )).fetchall()

    # Slot 1 embedding bilan solishtirish (asosiy verifikatsiya)
    slot1_conf = 0.0
    if existing_embs:
        slot1_emb = _parse_vec(existing_embs[0].emb_text)
        # ref photo embedding
        if ref_photo_b64:
            ref_result = await loop.run_in_executor(None, extract_embedding, ref_photo_b64)
            if ref_result:
                ref_emb, ref_quality, _ = ref_result
                slot1_conf = float(cosine_similarity(ref_emb, slot1_emb))
                # Boshqa mavjud embeddinglar bilan ham solishtir
                for r in existing_embs[1:]:
                    c = float(cosine_similarity(ref_emb, _parse_vec(r.emb_text)))
                    if c > slot1_conf:
                        slot1_conf = c

    result_log = {"slot2_updated": False, "slot3_updated": False, "db_conf": round(slot1_conf, 4)}

    # ── Slot 2: reference rasm (har safar match bo'lsa yangilanadi) ──
    if ref_photo_b64 and slot1_conf >= threshold:
        ref_result2 = ref_result if ref_result else await loop.run_in_executor(None, extract_embedding, ref_photo_b64)
        if ref_result2:
            ref_emb2, ref_quality2, _ = ref_result2
            if not ref_photo_b64.startswith("data:"):
                ref_photo_b64 = "data:image/jpeg;base64," + ref_photo_b64
            emb_str2 = "[" + ",".join(map(str, ref_emb2.tolist())) + "]"
            await _upsert_photo_slot(db, pid, 1, ref_photo_b64, float(ref_quality2), ref_emb2, emb_str2, existing_photos, existing_embs, person_ext_id=person_id)
            result_log["slot2_updated"] = True
    elif ref_photo_b64 and slot1_conf < threshold:
        print(f"[live-photo] {person_id}: ref rasm slot1 bilan mos kelmadi. conf={slot1_conf:.4f}")

    # Existing lists ni refresh (slot 2 o'zgangan bo'lishi mumkin)
    existing_photos2 = (await db.execute(
        text('SELECT id, quality FROM person_photos WHERE person_id=CAST(:pid AS uuid) ORDER BY created_at ASC'),
        {"pid": pid}
    )).fetchall()
    existing_embs2 = (await db.execute(
        text('SELECT id, quality, embedding::text AS emb_text FROM face_embeddings WHERE person_id=CAST(:pid AS uuid) ORDER BY created_at ASC'),
        {"pid": pid}
    )).fetchall()

    # ── Slot 3: live rasm (faqat aniqlik yaxshiroq bo'lsa yangilanadi) ──
    if live_photo_b64:
        live_result = await loop.run_in_executor(None, extract_embedding, live_photo_b64)
        if live_result:
            live_emb, live_quality, _ = live_result
            live_conf = 0.0
            for r in existing_embs2:
                c = float(cosine_similarity(live_emb, _parse_vec(r.emb_text)))
                if c > live_conf:
                    live_conf = c
            result_log["live_conf"] = round(live_conf, 4)

            if live_conf < threshold:
                print(f"[live-photo] {person_id}: live rasm bazaga mos kelmadi. conf={live_conf:.4f}")
            else:
                # Slot 3 mavjud bo'lsa — faqat yaxshiroq quality da yangilash
                slot3_exists = len(existing_photos2) > 2
                slot3_quality = float(existing_photos2[2].quality) if slot3_exists else 0.0
                if not slot3_exists or float(live_quality) > slot3_quality:
                    if not live_photo_b64.startswith("data:"):
                        live_photo_b64 = "data:image/jpeg;base64," + live_photo_b64
                    emb_str3 = "[" + ",".join(map(str, live_emb.tolist())) + "]"
                    await _upsert_photo_slot(db, pid, 2, live_photo_b64, float(live_quality), live_emb, emb_str3, existing_photos2, existing_embs2, person_ext_id=person_id)
                    result_log["slot3_updated"] = True
                    print(f"[live-photo] {person_id}: slot3 yangilandi. quality={live_quality:.4f} > {slot3_quality:.4f}")
                else:
                    print(f"[live-photo] {person_id}: slot3 yangilanmadi. quality={live_quality:.4f} <= {slot3_quality:.4f}")

    await db.commit()
    print(f"[live-photo] {person_id}: {result_log}")
    return result_log


# ─── Remove from project only (bazada qoladi) ───────────────

@router.delete(
    "/project-persons/{person_id}",
    status_code=200,
    summary="Shaxsni faqat loyihadan chiqarish",
    description="Shaxsni faqat loyihadan chiqaradi. Asosiy hodimlar bazasida qoladi.",
)
async def remove_from_project(
    person_id: str,
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _auth_admin_or_project(db, request, x_api_key)
    proj_id = ctx["proj_id"]
    if not proj_id:
        raise HTTPException(400, "Bu endpoint faqat proj-* kalit bilan ishlaydi")

    # Look up person in public schema
    person_row = (await db.execute(
        text('SELECT id FROM persons WHERE external_id = :eid'),
        {"eid": person_id}
    )).fetchone()

    if not person_row:
        raise HTTPException(status_code=404, detail="Shaxs topilmadi")

    # Remove from project_persons
    await db.execute(
        text('''
            DELETE FROM project_persons
            WHERE project_id = CAST(:pid AS uuid)
              AND person_id = CAST(:per_id AS uuid)
        '''),
        {"pid": proj_id, "per_id": person_row.id}
    )
    await db.commit()
    return {"removed": True, "person_id": person_id, "from_project_only": True}


# ─── WebSocket: Real-time identify stream ─────────────────────

@router.websocket("/identify/ws")
async def identify_ws(
    websocket: WebSocket,
    api_key: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    # Validate API key before accepting
    try:
        ctx = await _get_context(db, api_key)
    except HTTPException as e:
        await websocket.close(code=4401, reason=e.detail)
        return

    await websocket.accept()
    threshold = ctx["threshold"]
    proj_id = ctx["proj_id"]

    try:
        while True:
            try:
                img_data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
                continue

            # Run CPU-bound embedding extraction in thread pool
            loop = asyncio.get_event_loop()
            try:
                result = await loop.run_in_executor(None, extract_embedding, img_data)
            except Exception:
                await websocket.send_json({"found": False, "face_detected": False, "matches": []})
                continue

            if result is None:
                await websocket.send_json({"found": False, "face_detected": False, "matches": []})
                continue

            query_emb, _, _m = result
            emb_str = _vec_str(query_emb)

            rows = await db.execute(
                text('''
                    WITH project_person_ids AS (
                        SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                        UNION
                        SELECT dp.person_id FROM division_persons dp
                        JOIN project_divisions pd ON pd.division_id = dp.division_id
                        WHERE pd.project_id = CAST(:proj_id AS uuid)
                    )
                    SELECT p.external_id,
                           1 - (fe.embedding <=> CAST(:vec AS vector)) AS confidence
                    FROM face_embeddings fe
                    JOIN persons p ON p.id = fe.person_id
                    WHERE p.id IN (SELECT person_id FROM project_person_ids)
                    ORDER BY fe.embedding <=> CAST(:vec AS vector)
                    LIMIT 5
                '''),
                {"vec": emb_str, "proj_id": proj_id}
            )

            matches = []
            for row in rows.fetchall():
                conf = float(row.confidence)
                if conf >= threshold:
                    matches.append({"person_id": row.external_id, "confidence": round(conf, 4)})

            await websocket.send_json({
                "found": len(matches) > 0,
                "face_detected": True,
                "matches": matches,
            })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        import traceback
        print(f"[liveness_ws ERROR] {e}\n{traceback.format_exc()}")


# ─── WebSocket: Liveness detection (per-frame AntiSpoof) ─────
#
# Strategy: 3-model ONNX ansambl (facenox MiniFASNetV2-SE 128/RGB +
# minivision MiniFASNetV2 2.7x + V1SE 4.0x) scores each frame.
# Real face → score near 1.0; Photo/screen → score near 0.0.
# Require LIVE_FRAMES consecutive frames all passing threshold.
#
TOO_SMALL_W   = 0.12  # face_width < this → too far
TOO_LARGE_W   = 0.46  # face_width > this → too close
SPOOF_THR     = 0.60  # minimum real-face score per frame
LIVE_FRAMES   = 5     # passing frames (window ichida) needed to confirm live
LIVE_WINDOW   = 8     # median/count uchun oxirgi in-range kadrlar oynasi
HARD_FLOOR    = 0.15  # bitta kadr shundan past → oyna tozalanadi (aniq spoof signal)
SPOOF_REJECT  = 8     # consecutive spoof frames → reject immediately
PHONE_REJECT  = 3     # ketma-ket shuncha kadrda yuz ekran ichida → reject

# ── Active-liveness (harakat) — WS ochilgandan yuz topilgach JIM kuzatiladi ──
# Foydalanuvchidan hech narsa so'ralmaydi (ko'rsatma yo'q). Texture ikkilangan
# zonada (spoof_thr..CONFIDENT_LIVE) bo'lganda, harakat MAVJUDLIGI tirik dalil,
# YO'QLIGI esa "statik rasm/ekran" dalili sifatida ishlaydi.
# ear endi landmark_2d_106 dan (extent-ratio): ochiq ko'z ~0.30-0.37, yarim
# yumuq ~0.15-0.23, yumilgan <0.12 (2026-07-24 snapshot kalibrlash). Statik
# rasm bitta qiymatda ±0.02 tebranadi — LOW va HIGH ni birga qamrab ololmaydi.
BLINK_EAR_LOW  = 0.15  # shundan past → ko'z yumilgan
BLINK_EAR_HIGH = 0.28  # shundan yuqori → ko'z ochiq (sessiyada ikkalasi = blink)
# Kichik yuzda (fw~0.14) va past fps'da blink to'liq yumilish kadri tushmasligi
# mumkin (jonli log: blink kadri 0.18-0.20, median ~0.25) — NISBIY cho'kish ham
# blink hisoblanadi: min <= 0.75*median. Statik sessiya shovqini min/median~0.84
# (kuzatilgan) — trigger qilmaydi.
REL_BLINK_RATIO       = 0.75
REL_BLINK_MIN_SAMPLES = 8   # median barqaror bo'lishi uchun minimal kadr
# mar ham extent-ratio: kulganda og'iz kengayadi → nisbat PASAYADI (jonli log:
# 0.34->0.28, diapazon ~0.06); gapirganda ochilib oshadi. Statik shovqin ±0.01.
MAR_RANGE_MIN  = 0.06  # og'iz nisbati diapazoni (mimika: kulish/gapirish)
NOSE_STD_MIN   = 0.015 # burun uchining nisbiy siljish std'i (bosh burilishi/3D harakat)
MOTION_OBSERVE_SEC = 5.0   # shuncha SONIYA kuzatilib harakat topilmasa → statik
                           # rasm deb rad etiladi. Vaqt asosida — kadr-tezligiga
                           # bog'liq emas (sekin klientda ham blink uchun adolatli).
MOTION_OBSERVE_MIN_FRAMES = 12  # va kamida shuncha in-range kadr — tez klientda
                                # 2-3 kadr bilan shoshib rad etilmasin
FACE_SWITCH_SIM = 0.40  # joriy kadr embeddingi sessiya yuzidan kosinus o'xshashligi
                        # shundan past → kadrdagi YUZ ALMASHDI (boshqa odam/rasm
                        # tutildi) — yig'ilgan barcha dalillar reset. Aks holda
                        # hujumchi avval o'z jonli yuzi bilan blink yig'ib, keyin
                        # jabrlanuvchi rasmini ko'rsatishi mumkin edi.
# ── Yashirin harakat-buyrug'i (motion challenge, per-project ixtiyoriy) ──
# Standart aktiv-liveness oqimi: joylashish (too_far/too_close o'zi boshqaradi)
# → tekstura o'tadi → BITTA qarash-buyrug'i ("ozroq chapga/o'ngga qarang") →
# darhol tasdiq. Qarash bosqichi texture_ok'dan KEYIN ishlaydi va passiv motion
# gate'ni ALMASHTIRADI (ustiga qo'shilmaydi — "bajardim, yana tekshiryapti"
# bo'lmasin). Yo'nalish MANTIQIY: odam allaqachon bir tomonga qarab turgan
# bo'lsa teskarisi buyuriladi, markazda tasodifiy. Tekis rasm/ekran burilganda
# burunning yuz-box ichidagi nisbiy o'rni o'zgarmaydi (3D emas) — o'tmaydi;
# oldindan yozilgan video tasodifiy buyruq yo'nalishini bilmaydi.
# MASOFA buyruqlari (yaqinroq/uzoqroq) YO'Q — (1) joylashishni mavjud
# too_far/too_close allaqachon boshqaradi, (2) fw↔his mos kelmaydi (kamera FOV),
# har testda qayta kalibrlashni talab qildi, (3) masofa buyrug'ini qurilmani
# ushlagan hujumchi o'zi bajara oladi — faqat qarash 3D jonli boshni talab qiladi.
CHAL_MIN_BASELINE = 4    # buyruqdan oldin shuncha texture_ok kadr (baseline barqarorlashsin)
CHAL_TIMEOUT   = 8.0     # buyruq javobi uchun soniya
CHAL_YAW_DELTA = 0.06    # burun nisbiy-x baseline'dan shuncha siljisa — qarash bajarildi
                         # (jonli logda bosh burilishi 0.08-0.32 beradi, shovqin std ~0.015)
CHAL_LEAN      = 0.05    # burun markazdan shuncha chetda bo'lsa "qarab turgan" hisoblanadi


def _pick_look_cmd(nx: float) -> str:
    """Qarash yo'nalishini joriy bosh holatidan kelib chiqib tanlaydi.
    nx — burunning yuz-boxidagi nisbiy x (0.5 ≈ markaz; foydalanuvchi O'Z
    chapiga qaraganda burun kadrda o'ngga surilib nx OSHADI). Bir tomonga
    qarab turgan odamga teskarisi buyuriladi — ko'proq harakat talab qiladi
    va tabiiy ko'rinadi; markazda tasodifiy (bashorat qilib bo'lmasin)."""
    if nx >= 0.5 + CHAL_LEAN:
        return "look_right"  # o'z chapiga qarab turibdi → o'ngga qarang
    if nx <= 0.5 - CHAL_LEAN:
        return "look_left"
    return random.choice(("look_left", "look_right"))

NO_FACE_RESET = 5  # shuncha KETMA-KET kadr yuz topilmasa harakat dalili reset.
                   # Bitta-ikkita detektor-flicker yoki "yaqinroq keling/uzoqroq
                   # turing" bo'yicha harakatlanish dalilni O'CHIRMAYDI (foydalanuvchi
                   # ko'rsatmaga amal qilganda blink tarixi yo'qolmasin) — yuz
                   # almashishidan FACE_SWITCH embedding tekshiruvi himoya qiladi.


def _motion_evidence(ears: list, mars: list, noses: list) -> tuple[bool, str]:
    """Sessiya davomida tabiiy harakat bo'lganmi. Tekis foto/statik ekran'da
    bu signallar deyarli o'zgarmaydi.

    Returns (bor_yoqmi, sabab). Uchtadan bittasi yetarli:
      - blink: EAR yumilgan VA ochiq holatlar ikkalasi ham kuzatilgan
      - expression: og'iz ochilish diapazoni katta
      - head: burun uchining yuzga nisbiy siljishi (bosh 3D harakati)
    """
    reasons = []
    valid_ears = [e for e in ears if e is not None]
    if valid_ears:
        if min(valid_ears) < BLINK_EAR_LOW and max(valid_ears) > BLINK_EAR_HIGH:
            reasons.append("blink")
        elif len(valid_ears) >= REL_BLINK_MIN_SAMPLES:
            # Nisbiy cho'kish: past fps'da to'liq yumilish kadri tushmasa ham
            # yarim-yumilgan kadr medianga nisbatan sezilarli past bo'ladi.
            med = float(np.median(valid_ears))
            if med > 0 and min(valid_ears) <= med * REL_BLINK_RATIO:
                reasons.append("blink")
    if mars and (max(mars) - min(mars)) > MAR_RANGE_MIN:
        reasons.append("expression")
    if len(noses) >= 3:
        nx = [n[0] for n in noses]
        ny = [n[1] for n in noses]
        if float(np.std(nx)) > NOSE_STD_MIN or float(np.std(ny)) > NOSE_STD_MIN:
            reasons.append("head")
    return (len(reasons) > 0, ",".join(reasons) if reasons else "none")


PLANAR_ERR_MAX = 0.004  # gomografiya qoldiq xatosi / yuz kengligi — bundan past = tekis obyekt
                        # (konservativ boshlang'ich; [planarity] loglaridan kalibrlanadi)
PLANAR_MIN_SHIFT = 2.0  # px — burun shundan kam siljigan bo'lsa test ma'nosiz


def _planar_head_motion(pts_hist: list) -> tuple[bool, float]:
    """Kuzatilgan 'bosh harakati' tekis obyekt (foto/ekran qiyshaytirilishi)
    siljishimi? Eng katta siljigan kadr-jufti orasida gomografiya baholanadi.

    Tekis rasm: barcha 68 nuqta bitta tekislikda → gomografiya deyarli
    xatosiz tushuntiradi (qoldiq ≈ landmark shovqini).
    Tirik bosh burilishi: burun/jag' chuqurlik farqi parallaks beradi →
    qoldiq xato sezilarli. Returns (planar, norm_err) — norm_err<0 = test bo'lmadi.
    """
    import cv2
    if len(pts_hist) < 2:
        return False, -1.0
    base_pts, _ = pts_hist[0]
    best_pts, best_w, best_d = None, 1.0, -1.0
    for pts, w in pts_hist[1:]:
        d = float(np.linalg.norm(pts[30] - base_pts[30]))
        if d > best_d:
            best_d, best_pts, best_w = d, pts, w
    if best_pts is None or best_d < PLANAR_MIN_SHIFT:
        return False, -1.0
    H, _ = cv2.findHomography(base_pts.astype(np.float64), best_pts.astype(np.float64), 0)
    if H is None:
        return False, -1.0
    proj = np.hstack([base_pts, np.ones((len(base_pts), 1))]) @ H.T
    proj = proj[:, :2] / np.clip(proj[:, 2:3], 1e-9, None)
    norm_err = float(np.median(np.linalg.norm(proj - best_pts, axis=1))) / max(1.0, best_w)
    return norm_err < PLANAR_ERR_MAX, norm_err


def _run_liveness_frame(img_data: str, engine: str = "ensemble"):
    """Run face detection + anti-spoof (tanlangan engine) + phone-detect + motion cues + embedding."""
    from app.core.face_engine import load_image_from_source, liveness_landmarks, detect_faces_padded
    img = load_image_from_source(img_data)
    # Juda yaqin (kadrni to'ldirgan) yuz detektordan o'tmay qolsa hoshiya
    # bilan qayta uriniladi — bbox'lar qaytgan img'ga tegishli.
    faces, img = detect_faces_padded(img)
    if not faces:
        return None
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    h, w = img.shape[:2]
    face_width = float((face.bbox[2] - face.bbox[0]) / w)
    # Diapazon tashqarisida (too_far/too_close) anti-spoof baribir ishlatilmaydi —
    # ansamblni bekorga yurgizmaymiz (har kadrda ~60-80ms tejaladi).
    if face_width < TOO_SMALL_W:
        return {"status": "too_far", "face_width": face_width, "score": 0.0, "embedding": None, "phone": False, "cues": None}
    if face_width > TOO_LARGE_W:
        return {"status": "too_close", "face_width": face_width, "score": 0.0, "embedding": None, "phone": False, "cues": None}

    det = score_spoof(img, face.bbox, engine)
    cues = liveness_landmarks(face, face.bbox)  # ear/mar/nose (active-liveness uchun)

    screens = detect_screens(img)
    phone, screen = face_in_screens(screens, face.bbox, img.shape)
    is_screen, lb = letterbox_screen(img)  # simmetrik qora-zolak ekran signali
    # Per-model kalibrlash logi: veto chegarasini keyinchalik shu taqsimotdan tanlaymiz
    print(f"[anti_spoof] engine={det['engine']} fx={det['facenox']} mv={det['minivision']} "
          f"flip={det.get('flip')} score={det['score']} "
          f"mode={det['mode']} ctx={det['context_scale']} fw={face_width:.2f}"
          + (f" ear={cues['ear']:.3f} mar={cues['mar']:.3f}" if cues else "")
          + (f" screens={[(s['cls'], s['conf']) for s in screens]}" if screens else "")
          + (" PHONE_TRIGGER" if phone else "")
          + (f" LETTERBOX(L{lb['left']} R{lb['right']} C{lb['center_h']})" if is_screen else ""))
    return {
        "status": "ok",
        "face_width": face_width,
        "score": det["score"],
        "is_real": det["is_real"],
        "phone": phone,
        "screen": is_screen,
        "lowctx": det.get("mode") in ("facenox_lowctx", "mv_lowctx"),  # yaqin: harakat majburiy
        "cues": cues,
        # Debug: qaysi engine/model qaysi ball berganini WS javobida ko'rsatish uchun
        "det": {"engine": det.get("engine"), "mode": det.get("mode"),
                "fx": det.get("facenox"), "mv": det.get("minivision"),
                "flip": det.get("flip")},
        "embedding": face.embedding,  # for identify after liveness confirmed
        # Dekodlangan kadr — snapshot uchun (manba URL bo'lsa qayta yuklamaslik)
        "img": img,
    }


def _spoof_det_str(det: dict | None, reason: str | None = None) -> str | None:
    """Per-model ballarni audit log error_msg uchun ixcham satrga yig'adi."""
    if not det:
        return reason
    parts = [f"engine={det.get('engine')}"]
    if det.get("mode") and det.get("mode") != det.get("engine"):
        parts.append(f"mode={det['mode']}")
    for k in ("fx", "mv", "flip", "cloud"):
        if det.get(k) is not None:
            parts.append(f"{k}={det[k]}")
    if reason:
        parts.append(f"sabab={reason}")
    return " ".join(parts)


@router.websocket("/liveness/ws")
async def liveness_ws(
    websocket: WebSocket,
    api_key: str = Query(default=""),
    person_id: str = Query(default=""),
    # identify: liveness tasdig'idan keyin bazadan qidiriladimi.
    #   berilmasa ("") → loyiha sozlamasi (liveness_identify, default true).
    #   "0"/"false"/"no" → bazaga TEGMAYDI (sof liveness).
    #   "1"/"true"       → majburan qidiradi.
    # Query param loyiha sozlamasini bekor qiladi (integrator xohlasa).
    identify: str = Query(default=""),
    db: AsyncSession = Depends(get_db),
):
    # proj-* key YOKI admin JWT cookie — admin panel demo'si kalitsiz ishlaydi
    try:
        if api_key:
            ctx = await _get_context(db, api_key)
        else:
            token = websocket.cookies.get("access_token")
            if not token:
                await websocket.close(code=4401, reason="Auth kerak")
                return
            import jwt as _pyjwt
            try:
                _pyjwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
            except Exception:
                await websocket.close(code=4401, reason="Token yaroqsiz")
                return
            # Admin konteksti — loyiha doirasi yo'q
            srow = (await db.execute(text("SELECT settings FROM settings WHERE id = 1"))).fetchone()
            gs = srow.settings if srow and srow.settings else {}
            ctx = {
                "proj_id": None, "project_key": None, "is_admin": True,
                "threshold": float(gs.get("threshold", 0.45)),
                "model": gs.get("recognition_model", "ArcFace"),
                "spoof_threshold": gs.get("spoof_threshold", 0.5),
                "spoof_engine": gs.get("spoof_engine", "ensemble"),
                "save_snapshots": bool(gs.get("save_snapshots", True)),
                "cloud_liveness": bool(gs.get("cloud_liveness", False)),
                "anti_spoofing": bool(gs.get("anti_spoofing", False)),
                "motion_challenge": bool(gs.get("motion_challenge", False)),
                "liveness_identify": bool(gs.get("liveness_identify", True)),
            }
    except HTTPException as e:
        await websocket.close(code=4401, reason=e.detail)
        return

    await websocket.accept()
    loop = asyncio.get_event_loop()
    spoof_thr = float(ctx.get("spoof_threshold", SPOOF_THR))
    spoof_engine = ctx.get("spoof_engine", "ensemble")  # ensemble | flip | both
    save_snaps = bool(ctx.get("save_snapshots", True))  # false → rasm/DB snapshot yozilmaydi
    last_det = None  # oxirgi kadrning per-model ballari (spoof javobida ko'rsatiladi)
    cloud_enabled = bool(ctx.get("cloud_liveness", False))
    cloud_done = False  # kvota kichik (~100/oy) — sessiyaga faqat 1 chaqiruv
    # Sliding-window qaror: 5-kadr ketma-ket streak o'rniga oxirgi LIVE_WINDOW
    # kadr ichida LIVE_FRAMES ta o'tgan kadr + oyna mediani ≥ threshold.
    # Bitta shovqinli kadr (blur, yumilgan ko'z) endi progressni nolga tushirmaydi.
    score_window: deque = deque(maxlen=LIVE_WINDOW)
    spoof_streak    = 0
    phone_streak    = 0
    no_face_streak  = 0
    last_embedding  = None
    live_embeddings: list = []
    last_frame_data: str | None = None   # oxirgi qabul qilingan kadr (spoof uchun)
    # Active-liveness buferlari. MUHIM: harakat dalili faqat UZLUKSIZ kuzatilgan
    # BITTA yuzga tegishli bo'lishi kerak — yuz yo'qolsa (no_face/masofa) yoki
    # almashsa (FACE_SWITCH) buferlar tozalanadi, aks holda hujumchi o'z jonli
    # yuzidan yig'ilgan blink bilan keyin tutilgan rasmni tasdiqlata olardi.
    ear_hist:  deque = deque(maxlen=64)
    mar_hist:  deque = deque(maxlen=64)
    nose_hist: deque = deque(maxlen=64)
    pts_hist:  deque = deque(maxlen=64)  # (68x2 landmark, yuz kengligi) — planarity uchun
    identity_ref = None                  # kuzatilayotgan yuzning etalon embeddingi
    motion_obs_start: float | None = None  # harakat-kuzatuv boshlangan vaqt (monotonic)
    # Motion challenge holati (sessiyaga bitta tasodifiy buyruq)
    chal_enabled = bool(ctx.get("motion_challenge", False))
    chal_passed  = not chal_enabled      # o'chirilgan bo'lsa gate doim ochiq
    chal_cmd: str | None = None          # look_left | look_right
    chal_baseline: float | None = None   # buyruq berilgandagi burun nisbiy-x
    chal_start: float | None = None
    chal_inrange = 0
    chal_retry = 0  # noto'g'ri yo'nalish urinishlari (1 — qayta buyruq, 2 — spoof)

    def _reset_motion_evidence():
        nonlocal identity_ref, motion_obs_start
        nonlocal chal_passed, chal_cmd, chal_baseline, chal_start, chal_inrange, chal_retry
        ear_hist.clear(); mar_hist.clear(); nose_hist.clear(); pts_hist.clear()
        identity_ref = None
        motion_obs_start = None
        # Yuz yo'qoldi/almashdi — challenge ham qaytadan (yangi yuz javob bersin)
        chal_passed = not chal_enabled
        chal_cmd = None
        chal_baseline = None
        chal_start = None
        chal_inrange = 0
        chal_retry = 0

    async def _challenge_spoof_reject(reason: str = "challenge"):
        """Challenge muvaffaqiyatsiz — snapshot (HAR DOIM, hujum dalili) +
        audit + spoof javobi. Chaqiruvchi o'zi `return` qiladi."""
        try:
            import uuid as _uc, base64 as _bc, os as _oc
            snap_id = str(_uc.uuid4())
            live_path = None
            if last_frame_data:
                _SNAP_DIR = "/app/snapshots"
                _oc.makedirs(_SNAP_DIR, exist_ok=True)
                raw = last_frame_data.split(",", 1)[1] if "," in last_frame_data else last_frame_data
                with open(f"{_SNAP_DIR}/{snap_id}_live.jpg", "wb") as f:
                    f.write(_bc.b64decode(raw))
                live_path = f"/snapshots/{snap_id}_live.jpg"
            async with AsyncSessionLocal() as log_db:
                try:
                    if live_path is not None:
                        await log_db.execute(
                            text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) VALUES (CAST(:rid AS uuid), :r, :l)"),
                            {"rid": snap_id, "r": None, "l": live_path})
                    await write_audit_log(
                        log_db, action="liveness_verify",
                        person_id=person_id.strip() or None, result="spoof",
                        model=ctx.get("model"), project_key=ctx.get("project_key"),
                        request_id=snap_id,
                        error_msg=_spoof_det_str(last_det, f"challenge:{reason}"))
                    await log_db.commit()
                except Exception as _le:
                    await log_db.rollback()
                    print(f"[liveness_ws] challenge spoof log xato: {_le}")
        except Exception as _se:
            print(f"[liveness_ws] challenge snapshot xato: {_se}")
        await websocket.send_json({"status": "spoof", "reason": "challenge", "det": last_det})

    try:
        while True:
            try:
                img_data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
                continue
            last_frame_data = img_data

            try:
                info = await loop.run_in_executor(None, _run_liveness_frame, img_data, spoof_engine)
            except Exception:
                await websocket.send_json({"status": "error"})
                continue

            if info is None:
                score_window.clear()
                spoof_streak = 0
                phone_streak = 0
                live_embeddings = []
                last_embedding = None
                no_face_streak += 1
                if no_face_streak == NO_FACE_RESET:
                    # Yuz uzoq yo'qoldi — bu davr ichida almashtirilgan bo'lishi
                    # mumkin, harakat dalili endi ishonchsiz. (Qisqa flicker'da
                    # dalil saqlanadi; almashishni FACE_SWITCH ham ushlaydi.)
                    _reset_motion_evidence()
                await websocket.send_json({"status": "no_face"})
                continue
            no_face_streak = 0

            score = info["score"]

            if info["status"] in ("too_far", "too_close"):
                score_window.clear()
                spoof_streak    = 0
                phone_streak    = 0
                live_embeddings = []
                # Harakat dalili ATAYLAB saqlanadi: foydalanuvchi "yaqinroq/uzoqroq"
                # ko'rsatmasiga amal qilib harakatlanganda blink tarixi yo'qolmasin.
                # Yuz almashtirilsa keyingi in-range kadrda FACE_SWITCH ushlaydi
                # (identity_ref masofa buzilishida o'chirilmaydi).
                await websocket.send_json({"status": info["status"]})
                continue

            last_det = info.get("det") or last_det

            # Yuz almashishini tekshiramiz: joriy kadr embeddingi kuzatilayotgan
            # yuzdan keskin uzoqlashsa (boshqa odam/rasm tutildi), yig'ilgan
            # BARCHA dalillar (texture oynasi, harakat tarixi) eski yuzga
            # tegishli — hammasi reset, kuzatuv yangi yuzdan boshlanadi.
            emb = info.get("embedding")
            if emb is not None:
                if identity_ref is None:
                    identity_ref = emb
                else:
                    sim = float(np.dot(identity_ref, emb) /
                                (np.linalg.norm(identity_ref) * np.linalg.norm(emb) + 1e-9))
                    if sim < FACE_SWITCH_SIM:
                        print(f"[liveness_ws] FACE_SWITCH: sim={sim:.3f} — yuz almashdi, dalillar reset")
                        score_window.clear()
                        live_embeddings = []
                        last_embedding = None
                        _reset_motion_evidence()
                        identity_ref = emb

            # Harakat ishoralarini yuz uzluksiz kuzatilgan davr bo'yicha to'playmiz
            # (no_face/masofa/yuz-almashishda tozalanadi — blink bir necha soniyada bo'ladi).
            if info.get("cues"):
                if motion_obs_start is None:
                    motion_obs_start = time.monotonic()
                ear_hist.append(info["cues"]["ear"])
                mar_hist.append(info["cues"]["mar"])
                nose_hist.append(info["cues"]["nose"])
                if info["cues"].get("pts") is not None:
                    pts_hist.append((np.asarray(info["cues"]["pts"], dtype=np.float64),
                                     float(info["cues"].get("bw", 1.0))))

            # Yuz aniqlangan telefon ichida YOKI simmetrik qora-zolak (ekran
            # letterbox) — ansambl balli qanchalik yuqori bo'lmasin, mustaqil
            # spoof signali. Ikkalasi ham "yuz ekranda ko'rsatilayapti" degani.
            device = info["phone"] or info.get("screen", False)
            if device:
                phone_streak += 1
            else:
                phone_streak = 0

            # Face in range — check anti-spoof
            if score >= spoof_thr and not device:
                spoof_streak = 0
                score_window.append(score)
                live_embeddings.append(info["embedding"])
                last_embedding = info["embedding"]
            else:
                spoof_streak += 1
                if score < HARD_FLOOR or device:
                    # Aniq spoof signal — yig'ilgan progress ham bekor bo'ladi.
                    # (Kalibrlash: real yuz ansamblda 0.96–1.0, HARD_FLOOR=0.15
                    # dan pastga faqat haqiqiy hujum tushadi.)
                    score_window.clear()
                    live_embeddings = []
                else:
                    # Chegara atrofidagi kadr — oynada qoladi, median hisobiga kiradi
                    score_window.append(score)

            # Consecutive spoof/phone frames → reject immediately
            if spoof_streak >= SPOOF_REJECT or phone_streak >= PHONE_REJECT:
                spoof_reason = "phone" if phone_streak >= PHONE_REJECT else "texture"
                print(f"[liveness_ws] REJECT: spoof_streak={spoof_streak} phone_streak={phone_streak}")
                try:
                    import uuid as _uuid2, base64 as _b64s, os as _os
                    snap_id = str(_uuid2.uuid4())
                    live_path = None
                    # Spoof kadri HAR DOIM saqlanadi (hujum dalili) — save_snapshots
                    # faqat muvaffaqiyatli (live) snapshotlarni boshqaradi.
                    if last_frame_data:
                        _SNAP_DIR = "/app/snapshots"
                        _os.makedirs(_SNAP_DIR, exist_ok=True)
                        raw = last_frame_data.split(",", 1)[1] if "," in last_frame_data else last_frame_data
                        with open(f"{_SNAP_DIR}/{snap_id}_live.jpg", "wb") as f:
                            f.write(_b64s.b64decode(raw))
                        live_path = f"/snapshots/{snap_id}_live.jpg"
                    async with AsyncSessionLocal() as log_db:
                        try:
                            if live_path is not None:
                                await log_db.execute(
                                    text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) VALUES (CAST(:rid AS uuid), :r, :l)"),
                                    {"rid": snap_id, "r": None, "l": live_path}
                                )
                            await write_audit_log(
                                log_db,
                                action="liveness_verify",
                                person_id=person_id.strip() or None,
                                result="spoof",
                                model=ctx.get("model"),
                                project_key=ctx.get("project_key"),
                                request_id=snap_id,
                                error_msg=_spoof_det_str(last_det, spoof_reason),
                            )
                            await log_db.commit()
                        except Exception as _log_err:
                            await log_db.rollback()
                            print(f"[liveness_ws] spoof log xato: {_log_err}")
                except Exception as _snap_err:
                    print(f"[liveness_ws] snapshot saqlash xato: {_snap_err}")
                await websocket.send_json({"status": "spoof", "reason": spoof_reason,
                                           "score": round(float(score), 4), "det": last_det})
                return

            passing = sum(1 for s in score_window if s >= spoof_thr)
            window_median = float(np.median(score_window)) if score_window else 0.0
            progress = round(min(1.0, passing / LIVE_FRAMES), 2)

            texture_ok = passing >= LIVE_FRAMES and window_median >= spoof_thr

            # Tekstura hali yetarli emas — progress ko'rsatib davom etamiz.
            if not texture_ok:
                await websocket.send_json({"status": "in_range", "progress": progress,
                                           "score": score, "det": info.get("det")})
                continue

            # ── texture_ok: endi LIVENESS DALILI bosqichi ──
            # Standart oqim: joylashish (too_far/too_close) → tekstura → BITTA
            # harakat isboti → tasdiq. Isbot ikki xil bo'lishi mumkin:
            #   (A) chal_enabled: AKTIV challenge — "chapga/o'ngga qarang". Bosh
            #       burilishi 3D burun siljishini beradi (tekis rasm/ekran bera
            #       olmaydi) — bu passiv gate'dan KUCHLIROQ, uni ALMASHTIRADI.
            #   (B) chal_enabled=False: PASSIV gate — blink/mimika/bosh jim
            #       kuzatiladi (foydalanuvchidan hech narsa so'ralmaydi).
            if chal_enabled and not chal_passed:
                cues = info.get("cues")
                if cues is not None:
                    nx = float(cues["nose"][0])
                    if chal_cmd is None:
                        # Baseline barqarorlashsin, keyin bitta buyruq. Yo'nalish
                        # joriy bosh holatidan: bir tomonga qarab tursa teskarisi.
                        chal_inrange += 1
                        if chal_inrange >= CHAL_MIN_BASELINE:
                            chal_cmd = _pick_look_cmd(nx)
                            chal_baseline = nx
                            chal_start = time.monotonic()
                            print(f"[challenge] buyruq={chal_cmd} baseline nx={nx:.3f}")
                    else:
                        # Oynasiz kadr: O'Z chapiga qarasa burun kadrda o'ngga
                        # suriladi (nx oshadi). Tekis rasm burilsa nx o'zgarmaydi.
                        dnx = nx - chal_baseline
                        if chal_cmd == "look_left":
                            done, wrong = dnx >= CHAL_YAW_DELTA, dnx <= -CHAL_YAW_DELTA
                        else:  # look_right
                            done, wrong = dnx <= -CHAL_YAW_DELTA, dnx >= CHAL_YAW_DELTA
                        print(f"[challenge] kutish {chal_cmd}: dnx={dnx:+.3f} "
                              f"t={time.monotonic() - chal_start:.1f}s")
                        if done:
                            chal_passed = True
                            print(f"[challenge] BAJARILDI: {chal_cmd} dnx={dnx:+.3f} "
                                  f"t={time.monotonic() - chal_start:.1f}s")
                        elif wrong:
                            # Teskari to'liq burilish: 1-marta yangi buyruq (adashish
                            # mumkin), 2-marta spoof (chayqaladigan video ikkalasiga
                            # buriladi).
                            chal_retry += 1
                            if chal_retry >= 2:
                                print("[liveness_ws] CHALLENGE_SPOOF: wrong_direction")
                                await _challenge_spoof_reject("wrong_direction")
                                return
                            chal_cmd = _pick_look_cmd(nx)
                            chal_baseline = nx
                            chal_start = time.monotonic()
                            print(f"[challenge] teskari — QAYTA buyruq={chal_cmd} nx={nx:.3f}")
                        elif time.monotonic() - chal_start > CHAL_TIMEOUT:
                            print("[liveness_ws] CHALLENGE_SPOOF: timeout")
                            await _challenge_spoof_reject("timeout")
                            return
                # Challenge hali o'tmadi — buyruq/kutish statusini yuboramiz.
                if not chal_passed:
                    await websocket.send_json({"status": chal_cmd or "in_range",
                                               "challenge": True, "progress": progress,
                                               "score": round(float(score), 4),
                                               "det": info.get("det")})
                    continue
                # chal_passed → to'g'ridan-to'g'ri tasdiqqa (passiv gate O'TKAZILADI)

            elif not chal_enabled and (info.get("det") or {}).get("engine") == "flip":
                # FLIP engine FAOL (fallback emas): harakat TALAB QILINMAYDI.
                # FLIP cross-domain tekstura modeli — replay/print hujumlarini
                # kadrning o'zidan tutadi, foydalanuvchidan blink/harakat so'ralmaydi.
                # (Model yuklanmagan bo'lsa engine "ensemble(fallback)" bo'ladi va
                # quyidagi passiv harakat sharti kuchda qoladi.)
                motion_why = "flip-engine"

            elif not chal_enabled:
                # PASSIV harakat gate (challenge o'chiq). Harakat HAR DOIM majburiy —
                # texture 0.9+ bo'lsa ham (sifatli ekran texture'ni aldashi mumkin,
                # lekin statik ekran/rasm qimirlamaydi).
                motion_ok, motion_why = _motion_evidence(list(ear_hist), list(mar_hist), list(nose_hist))
                # Planarity: harakat FAQAT "bosh" bo'lsa — qo'lda qimirlatilgan
                # tekis foto/ekran bo'lishi mumkin, gomografiya bilan tekshiramiz.
                if motion_ok and motion_why == "head":
                    planar, perr = _planar_head_motion(list(pts_hist))
                    print(f"[planarity] norm_err={perr:.4f} planar={planar}")
                    if planar:
                        motion_ok = False
                        motion_why = "head(flat)"

                if not motion_ok:
                    observed = len(nose_hist)
                    elapsed = (time.monotonic() - motion_obs_start) if motion_obs_start else 0.0
                    if elapsed < MOTION_OBSERVE_SEC or observed < MOTION_OBSERVE_MIN_FRAMES:
                        await websocket.send_json({"status": "in_range", "progress": progress, "score": round(score, 4), "det": info.get("det")})
                        continue
                    print(f"[liveness_ws] NO_MOTION_SPOOF: median={window_median:.3f} "
                          f"observed={observed} elapsed={elapsed:.1f}s harakat=yo'q → rasm/statik ekran")
                    try:
                        import uuid as _uuidm, base64 as _b64m, os as _osm
                        snap_id = str(_uuidm.uuid4())
                        live_path = None
                        if last_frame_data:  # spoof kadri HAR DOIM saqlanadi
                            _SNAP_DIR = "/app/snapshots"
                            _osm.makedirs(_SNAP_DIR, exist_ok=True)
                            raw = last_frame_data.split(",", 1)[1] if "," in last_frame_data else last_frame_data
                            with open(f"{_SNAP_DIR}/{snap_id}_live.jpg", "wb") as f:
                                f.write(_b64m.b64decode(raw))
                            live_path = f"/snapshots/{snap_id}_live.jpg"
                        async with AsyncSessionLocal() as log_db:
                            try:
                                if live_path is not None:
                                    await log_db.execute(
                                        text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) VALUES (CAST(:rid AS uuid), :r, :l)"),
                                        {"rid": snap_id, "r": None, "l": live_path})
                                await write_audit_log(
                                    log_db, action="liveness_verify",
                                    person_id=person_id.strip() or None, result="spoof",
                                    model=ctx.get("model"), project_key=ctx.get("project_key"),
                                    request_id=snap_id,
                                    error_msg=_spoof_det_str(last_det, "no_motion"))
                                await log_db.commit()
                            except Exception as _le:
                                await log_db.rollback()
                                print(f"[liveness_ws] no-motion spoof log xato: {_le}")
                    except Exception as _se:
                        print(f"[liveness_ws] no-motion snapshot xato: {_se}")
                    await websocket.send_json({"status": "spoof", "reason": "no_motion",
                                               "score": round(float(score), 4), "det": last_det})
                    return

            # ── Tasdiq: challenge o'tdi YOKI passiv motion o'tdi ──
            if True:
                # Luxand cloud "ikkinchi fikr" — sessiyaga bir marta, yakuniy
                # tasdiqdan oldin. Fail-open: xizmat javob bermasa davom etамiz.
                if cloud_enabled and not cloud_done:
                    cloud_done = True
                    def _cloud_from_b64(b64):
                        from app.core.face_engine import load_image_from_source
                        from app.core.cloud_liveness import luxand_check
                        return luxand_check(load_image_from_source(b64))
                    try:
                        cloud_real, cloud_raw = await loop.run_in_executor(
                            None, _cloud_from_b64, last_frame_data)
                    except Exception as _ce:
                        cloud_real, cloud_raw = None, f"xato: {_ce}"
                    print(f"[cloud_liveness] real={cloud_real} raw={cloud_raw}")
                    if cloud_real is False:
                        if last_det is not None:
                            last_det = {**last_det, "cloud": "fake"}
                        print("[liveness_ws] CLOUD_SPOOF: Luxand kadrga fake dedi")
                        try:
                            async with AsyncSessionLocal() as log_db:
                                await write_audit_log(
                                    log_db, action="liveness_verify",
                                    person_id=(person_id.strip() or None) if person_id else None,
                                    result="spoof", model=ctx.get("model"),
                                    project_key=ctx.get("project_key"),
                                    error_msg=_spoof_det_str(last_det, "cloud"))
                                await log_db.commit()
                        except Exception as _cle:
                            print(f"[liveness_ws] cloud spoof log xato: {_cle}")
                        await websocket.send_json({"status": "spoof", "reason": "cloud",
                                                   "score": round(float(score), 4), "det": last_det})
                        return
                    if cloud_real is True and last_det is not None:
                        last_det = {**last_det, "cloud": "real"}

                # motion_why faqat passiv tarmoqda aniqlanadi; challenge tarmog'ida
                # sabab — bajarilgan buyruq (aks holda NameError → WS jim o'lardi).
                confirm_why = f"challenge:{chal_cmd}" if chal_enabled else motion_why
                print(f"[liveness_ws] CONFIRM: median={window_median:.3f} motion={confirm_why}")
                # Liveness confirmed — identify with averaged embedding for robustness
                # Average all live-streak embeddings so a single bad frame doesn't cause "not found"
                if live_embeddings:
                    avg = np.mean(live_embeddings, axis=0)
                    norm = np.linalg.norm(avg)
                    last_embedding = (avg / norm) if norm > 0 else avg

                # Query param bo'lsa u hal qiladi; bo'lmasa loyiha sozlamasi.
                _id_q = identify.strip().lower()
                if _id_q in ("0", "false", "no"):
                    do_identify = False
                elif _id_q in ("1", "true", "yes"):
                    do_identify = True
                else:
                    do_identify = bool(ctx.get("liveness_identify", True))
                identify_result = {"found": False, "matches": []} if do_identify else {}
                log_result, log_conf = ("not_found", None) if do_identify else ("live", None)
                if last_embedding is not None and do_identify:
                    try:
                        threshold = ctx["threshold"]
                        proj_id = ctx["proj_id"]
                        # Fresh session — WebSocket ulanishi uzoq ochiq turadi,
                        # eski db sessiyasi eskirib qolishi mumkin.
                        emb_str_ws = _vec_str(last_embedding)
                        req_pid_filter = person_id.strip() if person_id and person_id.strip() else None
                        # proj_id bo'lsa — loyiha doirasi; admin (None) bo'lsa — hamma persons
                        if proj_id is not None:
                            scope_cte = '''
                                WITH project_person_ids AS (
                                    SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
                                    UNION
                                    SELECT dp.person_id FROM division_persons dp
                                    JOIN project_divisions pd ON pd.division_id = dp.division_id
                                    WHERE pd.project_id = CAST(:proj_id AS uuid)
                                )
                            '''
                            scope_where = "p.id IN (SELECT person_id FROM project_person_ids)"
                        else:
                            scope_cte = ""
                            scope_where = "TRUE"
                        async with AsyncSessionLocal() as fresh_db:
                            if req_pid_filter:
                                # 1:1 verify — faqat berilgan person bilan solishtirish
                                ann_rows = (await fresh_db.execute(
                                    text(scope_cte + f'''
                                        SELECT p.external_id, p.metadata,
                                               1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
                                        FROM face_embeddings fe
                                        JOIN persons p ON p.id = fe.person_id
                                        WHERE {scope_where}
                                          AND p.external_id = :pid
                                        GROUP BY p.id, p.external_id, p.metadata
                                    '''),
                                    {"vec": emb_str_ws, "proj_id": proj_id, "pid": req_pid_filter}
                                )).fetchall()
                            else:
                                # 1:N identify — person_id berilmagan
                                ann_rows = (await fresh_db.execute(
                                    text(scope_cte + f'''
                                        SELECT p.external_id, p.metadata,
                                               1 - MIN(fe.embedding <=> CAST(:vec AS vector)) AS confidence
                                        FROM face_embeddings fe
                                        JOIN persons p ON p.id = fe.person_id
                                        WHERE {scope_where}
                                        GROUP BY p.id, p.external_id, p.metadata
                                        ORDER BY MIN(fe.embedding <=> CAST(:vec AS vector))
                                        LIMIT 10
                                    '''),
                                    {"vec": emb_str_ws, "proj_id": proj_id}
                                )).fetchall()

                        all_sorted = [
                            {"person_id": r.external_id, "confidence": round(float(r.confidence), 4), "metadata": r.metadata or {}}
                            for r in ann_rows
                        ]
                        matches = [v for v in all_sorted if v["confidence"] >= threshold][:5]
                        top_candidate = all_sorted[0] if all_sorted else None

                        found = len(matches) > 0
                        identify_result = {"found": found, "matches": matches}
                        if top_candidate:
                            identify_result["top_candidate"] = {
                                "person_id":  top_candidate["person_id"],
                                "confidence": top_candidate["confidence"],
                            }

                        # Log (stdout + audit)
                        req_pid = req_pid_filter
                        req_pid_label = req_pid or "(noma'lum)"
                        top_match = matches[0] if found else None
                        if not found:
                            tc_info = f"{top_candidate['person_id']} ({top_candidate['confidence']:.4f})" if top_candidate else "yo'q"
                            print(f"[liveness_ws] TOPILMADI: so'raldi='{req_pid_label}', eng_yaqin={tc_info}, threshold={threshold}")
                            log_result = "not_found"
                            log_conf = top_candidate["confidence"] if top_candidate else 0.0
                        elif top_match and req_pid and top_match["person_id"].lower() != req_pid.lower():
                            print(f"[liveness_ws] MOS EMAS: so'raldi='{req_pid_label}', topildi='{top_match['person_id']}' ({top_match['confidence']:.4f})")
                            log_result = "no_match"
                            log_conf = top_match["confidence"]
                        else:
                            print(f"[liveness_ws] TASDIQLANDI: '{top_match['person_id']}' ({top_match['confidence']:.4f})")
                            log_result = "match"
                            log_conf = top_match["confidence"]

                    except Exception as e:
                        import traceback
                        print(f"[liveness identify ERROR] {e}\n{traceback.format_exc()}")

                # Tasdiqlangan jonli kadrni snapshot qilib saqlaymiz va javobga
                # qo'shamiz — integrator (masalan HRM) kadrni o'zi buferlamasdan
                # `live_photo` URL'ini to'g'ridan-to'g'ri /compare ga bera oladi.
                snapshot_info = {}
                if save_snaps and last_frame_data:
                    try:
                        import uuid as _uuid3, base64 as _b64l, os as _osl
                        snap_id = str(_uuid3.uuid4())
                        _SNAP_DIR = "/app/snapshots"
                        _osl.makedirs(_SNAP_DIR, exist_ok=True)
                        raw = last_frame_data.split(",", 1)[1] if "," in last_frame_data else last_frame_data
                        with open(f"{_SNAP_DIR}/{snap_id}_live.jpg", "wb") as f:
                            f.write(_b64l.b64decode(raw))
                        live_path = f"/snapshots/{snap_id}_live.jpg"
                        async with AsyncSessionLocal() as snap_db:
                            try:
                                await snap_db.execute(
                                    text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) VALUES (CAST(:rid AS uuid), :r, :l)"),
                                    {"rid": snap_id, "r": None, "l": live_path}
                                )
                                await snap_db.commit()
                            except Exception as _db_err:
                                await snap_db.rollback()
                                print(f"[liveness_ws] live snapshot DB xato: {_db_err}")
                        snapshot_info = {"snapshot_id": snap_id, "live_photo": live_path}
                    except Exception as _snap_err:
                        print(f"[liveness_ws] live snapshot xato: {_snap_err}")

                # Audit: FAQAT identify rejimida yoziladi (liveness'ning o'zi
                # yakuniy natija — match/no_match/not_found). Sof-liveness rejimida
                # (do_identify=False) yozilmaydi — chunki keyin /compare o'zining
                # match/no_match qatorini yozadi; ikkita qator ortiqcha bo'lardi.
                # (Spoof holati bu yergacha yetmaydi — u yuqorida alohida yoziladi.)
                if do_identify:
                    try:
                        async with AsyncSessionLocal() as audit_db:
                            await write_audit_log(
                                audit_db, action="liveness_verify",
                                person_id=(person_id.strip() or None) if person_id else None,
                                result=log_result,
                                confidence=float(log_conf) if log_conf is not None else None,
                                model=ctx.get("model"), project_key=ctx.get("project_key"),
                                request_id=snapshot_info.get("snapshot_id"),
                                error_msg=_spoof_det_str(last_det))
                            await audit_db.commit()
                    except Exception as _ae:
                        print(f"[liveness_ws] live audit log xato: {_ae}")

                await websocket.send_json({"status": "live", **identify_result, **snapshot_info})
                return

    except WebSocketDisconnect:
        pass
    except Exception as _ws_err:
        # Jim yutmaymiz — aks holda mantiqiy xato (NameError va h.k.) sessiyani
        # sokin o'ldiradi va debug qilib bo'lmaydi.
        import traceback
        print(f"[liveness_ws ERROR] {_ws_err}\n{traceback.format_exc()}")
