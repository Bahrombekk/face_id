"""
Yuz tahlili endpointlari:
  POST /analyze-emotion          — his-tuyg'u tahlili (base64/URL)
  POST /analyze-emotion/upload   — his-tuyg'u tahlili (fayl yuklash)
  POST /compare-faces            — 1 rasmni ≤10 ta rasm bilan solishtirish
  POST /compare-faces/upload     — 1:1 solishtirish (2 ta fayl)
  POST /compare-faces/compare    — 1:1 solishtirish (URL yoki base64)
  POST /face-inspect             — detect + recognize + emotion (base64/URL)
  POST /face-inspect/upload      — detect + recognize + emotion (fayl yuklash)
  POST /check-face               — yuz bazada bormi tekshirish
  GET  /stats                    — tashkilot statistikasi
  POST /enroll/upload            — fayl orqali ro'yxatdan o'tkazish
  POST /recognize/upload         — fayl orqali aniqlash (identify)
"""

import asyncio
import io
import json
import time
import uuid
import numpy as np
from pydantic import BaseModel, Field

from fastapi import (
    APIRouter, BackgroundTasks, Header, HTTPException, Depends, Request,
    UploadFile, File, Form,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.db.database import get_db, AsyncSessionLocal
from app.core.face_engine import (
    extract_embedding, cosine_similarity, get_face_app, load_image_from_source,
)
from app.core.emotion_engine import analyze_emotion_from_image_bgr
from app.core.logger import write_audit_log

import cv2

router = APIRouter(tags=["Yuz Tahlili"])


class ImageBody(BaseModel):
    image: str

    model_config = {
        "json_schema_extra": {
            "examples": [{"image": "data:image/jpeg;base64,/9j/4AAQ..."}]
        }
    }


class StoredImage(BaseModel):
    id: str
    image: str


class CompareTwoImagesBody(BaseModel):
    """1:1 solishtirish uchun — har bir maydon base64 yoki http(s):// URL."""
    image1: str = Field(..., min_length=1, description="1-rasm: base64 yoki https:// URL")
    image2: str = Field(..., min_length=1, description="2-rasm: base64 yoki https:// URL")

    model_config = {
        "json_schema_extra": {
            "examples": [{
                "image1": "https://example.com/passport.jpg",
                "image2": "data:image/jpeg;base64,/9j/4AAQSkZJRg...",
            }]
        }
    }


class CompareFacesBody(BaseModel):
    live_image: str
    stored_images: list[StoredImage]

    model_config = {
        "json_schema_extra": {
            "examples": [{
                "live_image": "data:image/jpeg;base64,/9j/4AAQ...",
                "stored_images": [
                    {"id": "photo1", "image": "data:image/jpeg;base64,/9j/4AAQ..."},
                ]
            }]
        }
    }


# ─── Helpers ─────────────────────────────────────────────────

def _vec_str(arr: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.8f}" for x in arr.tolist()) + "]"


def _parse_vec(val) -> np.ndarray:
    if isinstance(val, str):
        return np.array([float(x) for x in val.strip("[]").split(",")])
    return np.array(val)


def _ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")


def _key_prefix(api_key: str) -> str:
    return api_key[:12] + "..."


async def _get_context(db: AsyncSession, api_key: str) -> dict:
    """Look up project + global settings. Returns ctx dict."""
    proj = (await db.execute(
        text("SELECT id, key, is_active, settings FROM projects WHERE key = :key"),
        {"key": api_key}
    )).fetchone()
    if not proj:
        raise HTTPException(status_code=401, detail="API key yaroqsiz")
    if not proj.is_active:
        raise HTTPException(status_code=403, detail="Loyiha faol emas")

    global_row = (await db.execute(
        text("SELECT settings FROM settings WHERE id = 1")
    )).fetchone()
    gs = global_row.settings if global_row else {}
    ps = proj.settings or {}

    return {
        "project_id": str(proj.id),
        "project_key": proj.key,
        "threshold": float(ps.get("threshold", gs.get("threshold", 0.45))),
        "model": gs.get("recognition_model", "ArcFace"),
        "det_model": gs.get("detection_model", "RetinaFace"),
        "anti_spoofing": bool(ps.get("anti_spoofing", gs.get("anti_spoofing", False))),
        "save_snapshots": bool(ps.get("save_snapshots", gs.get("save_snapshots", True))),
    }


def _img_from_upload(file: UploadFile) -> np.ndarray:
    """UploadFile → BGR numpy array."""
    contents = file.file.read()
    arr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Fayl noto'g'ri rasm formatida")
    return img


def _img_from_str(src: str, field: str) -> np.ndarray:
    """base64 matn yoki http(s):// URL → BGR numpy array.

    SSRF himoyasi load_image_from_source ichidagi _assert_public_url'da.
    """
    try:
        return load_image_from_source(src)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"{field}: {e}")
    except Exception:
        raise HTTPException(status_code=400, detail=f"{field}: rasmni yuklab bo'lmadi")


async def _optional_ctx(db: AsyncSession, api_key: str | None) -> dict | None:
    """api_key berilgan bo'lsa loyiha kontekstini oladi (yaroqsiz bo'lsa 401).

    Berilmagan bo'lsa None — so'rov baribir bajariladi (endpointlar tarixan
    ochiq), lekin audit logga project_key yozilmaydi.
    """
    if not api_key:
        return None
    return await _get_context(db, api_key)


async def _log_compare(
    db: AsyncSession,
    *,
    ctx: dict | None,
    request: Request,
    api_key: str | None,
    result: str,
    latency_ms: int,
    request_id: str,
    confidence: float | None = None,
    error_msg: str | None = None,
) -> None:
    """compare-faces endpointlari uchun audit log yozish (action='compare_faces').

    request_id — snapshot bilan bir xil UUID. Logs sahifasidagi modal shu ID
    bo'yicha /compare/snapshot/{id} dan solishtirilgan rasmlarni oladi.
    """
    await write_audit_log(
        db,
        action="compare_faces",
        result=result,
        confidence=confidence,
        model=ctx["model"] if ctx else None,
        detection_model=ctx["det_model"] if ctx else None,
        latency_ms=latency_ms,
        ip_address=_ip(request),
        api_key_prefix=_key_prefix(api_key) if api_key else None,
        project_key=ctx["project_key"] if ctx else None,
        error_msg=error_msg,
        request_id=request_id,
    )
    await db.commit()


_SNAP_DIR = "/app/snapshots"


async def _save_compare_snapshots(
    snap_id: str, img1: np.ndarray, img2: np.ndarray
) -> None:
    """Solishtirilgan ikki rasmni fayl qilib saqlab, compare_snapshots ga yozadi.

    Logs sahifasidagi "Log tafsilotlari" modali rasmlarni shu jadvaldan oladi
    (`GET /compare/snapshot/{request_id}`), shuning uchun request_id audit
    logdagi bilan bir xil bo'lishi shart.

    Fon vazifasi sifatida chaqiriladi — javob kechikmasligi uchun. Xato bo'lsa
    faqat log yoziladi, so'rov muvaffaqiyatli hisoblanadi.
    """
    try:
        import os
        os.makedirs(_SNAP_DIR, exist_ok=True)

        def _write(img: np.ndarray, suffix: str) -> str:
            fname = f"{snap_id}_{suffix}.jpg"
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
            if not ok:
                raise ValueError(f"{suffix}: JPEG kodlash muvaffaqiyatsiz")
            with open(f"{_SNAP_DIR}/{fname}", "wb") as f:
                f.write(buf.tobytes())
            return f"/snapshots/{fname}"

        ref_path = await asyncio.to_thread(_write, img1, "ref")
        live_path = await asyncio.to_thread(_write, img2, "live")

        # Fon vazifasi — so'rov sessiyasi yopilgan, yangisini ochamiz
        async with AsyncSessionLocal() as bg_db:
            await bg_db.execute(
                text("INSERT INTO compare_snapshots (request_id, ref_photo, live_photo) "
                     "VALUES (CAST(:rid AS uuid), :r, :l) ON CONFLICT (request_id) DO NOTHING"),
                {"rid": snap_id, "r": ref_path, "l": live_path},
            )
            await bg_db.commit()
    except Exception as e:
        print(f"[compare-faces] snapshot saqlash xato: {e}")


def _detect_faces(img_bgr: np.ndarray) -> tuple[list, np.ndarray]:
    # MUHIM: insightface BGR kutadi (loyihaning qolgan joylari — enroll/verify/
    # liveness — ham BGR beradi). Ilgari bu yerda RGB'ga aylantirib yuborilardi:
    # rang kanallari almashib, chegara-holat rasmlarda detektor yuz topolmay
    # qolar va embeddinglar enroll'dagilar bilan nomuvofiq bo'lardi.
    # detect_faces_padded: juda yaqin kadrlangan yuzda hoshiya bilan qayta urinadi.
    # Returns (faces, img) — bbox'lar qaytgan img koordinatalarida!
    from app.core.face_engine import detect_faces_padded
    return detect_faces_padded(img_bgr)


def _largest_face(faces: list):
    return max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))


# Project-scope CTE — faqat shu loyihaga (to'g'ridan yoki division orqali)
# bog'langan person_id larni qaytaradi. HAR BIR recognition so'rovi shu bilan
# filtrlanishi shart, aks holda bir loyiha boshqa loyihaning yuzlarini taniydi
# (tenantlararo IDOR). :proj_id bind-parametri talab qilinadi.
_SCOPE_CTE = '''
    WITH project_person_ids AS (
        SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
        UNION
        SELECT dp.person_id FROM division_persons dp
        JOIN project_divisions pd ON pd.division_id = dp.division_id
        WHERE pd.project_id = CAST(:proj_id AS uuid)
    )
'''


# ─── Emotion Analysis ─────────────────────────────────────────

@router.post(
    "/analyze-emotion",
    summary="His-tuyg'u tahlili (base64/URL)",
    description=(
        "Rasmdan his-tuyg'ularni tahlil qiladi — **Happy, Sad, Angry, Neutral** va h.k.\n\n"
        "- `image` — base64 yoki `https://` URL\n\n"
        "DeepFace modeli ishlatiladi (FER2013 asosida)."
    ),
)
async def analyze_emotion(body: ImageBody):
    image = body.image
    if not image:
        raise HTTPException(status_code=400, detail="image maydoni kerak")
    try:
        img = load_image_from_source(image)
    except Exception:
        raise HTTPException(status_code=400, detail="Rasmni yuklab bo'lmadi")
    try:
        result = analyze_emotion_from_image_bgr(img)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tahlil xatosi: {str(e)}")
    return {"status": "OK", **result}


@router.post(
    "/analyze-emotion/upload",
    summary="His-tuyg'u tahlili (fayl yuklash)",
    description="Yuklangan fayl (jpg/png) dan his-tuyg'ularni tahlil qiladi.",
)
async def analyze_emotion_upload(file: UploadFile = File(...)):
    img = _img_from_upload(file)
    try:
        result = analyze_emotion_from_image_bgr(img)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tahlil xatosi: {str(e)}")
    return {"status": "OK", **result}


# ─── Face Comparison ─────────────────────────────────────────

@router.post(
    "/compare-faces",
    summary="Rasmlarni solishtirish (1 vs N)",
    description=(
        "Bitta live rasmni bir nechta (maks 10 ta) saqlangan rasm bilan solishtiradi.\n\n"
        "**Request body:**\n"
        "```json\n"
        "{\n"
        '  "live_image": "base64...",\n'
        '  "stored_images": [\n'
        '    {"id": "photo1", "image": "base64..."},\n'
        '    {"id": "photo2", "image": "https://..."}\n'
        "  ]\n"
        "}\n"
        "```"
    ),
)
async def compare_faces(body: CompareFacesBody):
    live_image = body.live_image
    stored_images = body.stored_images

    if not stored_images:
        raise HTTPException(status_code=400, detail="stored_images ro'yxati kerak")
    if len(stored_images) > 10:
        raise HTTPException(status_code=400, detail="Maksimal 10 ta rasm qabul qilinadi")

    # Live embedding
    try:
        live_img = load_image_from_source(live_image)
    except Exception:
        raise HTTPException(status_code=400, detail="live_image yuklab bo'lmadi")

    live_faces, live_img = _detect_faces(live_img)
    if not live_faces:
        raise HTTPException(status_code=400, detail="Live rasmda yuz topilmadi")

    live_emb = _largest_face(live_faces).embedding

    results = []
    for idx, item in enumerate(stored_images):
        image_id = item.id if hasattr(item, "id") else item.get("id", f"image_{idx}")
        img_src = item.image if hasattr(item, "image") else item.get("image")

        if not img_src:
            results.append({"image_id": image_id, "error": "image_data_missing",
                             "similarity_score": -1, "probability_percent": 0, "same_person": False})
            continue

        try:
            stored_img = load_image_from_source(img_src)
            stored_faces, stored_img = _detect_faces(stored_img)
            if not stored_faces:
                results.append({"image_id": image_id, "error": "Yuz topilmadi",
                                 "similarity_score": -1, "probability_percent": 0, "same_person": False})
                continue

            stored_emb = _largest_face(stored_faces).embedding
            sim = cosine_similarity(live_emb, stored_emb)
            prob = round((sim + 1) / 2 * 100, 2)
            results.append({
                "image_id": image_id,
                "similarity_score": round(sim, 4),
                "probability_percent": prob,
                "same_person": sim > 0.45,
            })
        except Exception as e:
            results.append({"image_id": image_id, "error": str(e)[:80],
                             "similarity_score": -1, "probability_percent": 0, "same_person": False})

    valid = [r for r in results if "error" not in r]
    if not valid:
        raise HTTPException(status_code=400, detail="Hech bir rasmdan yuz topilmadi")

    best = max(valid, key=lambda x: x["similarity_score"])
    sorted_results = sorted(results, key=lambda x: x.get("similarity_score", -1), reverse=True)

    return {
        "best_match": best,
        "all_results": sorted_results,
        "total_compared": len(valid),
        "total_images": len(stored_images),
    }


def _compare_result(img1: np.ndarray, img2: np.ndarray) -> dict | None:
    """Ikki BGR rasmdan eng katta yuzlarni olib o'xshashlikni hisoblaydi.

    Yuz topilmasa {"no_face": ["image1"|"image2", ...]} qaytaradi — chaqiruvchi
    buni audit logga "no_face" deb yozib, qaysi rasmda ekanini 400 da aytadi.

    /compare-faces/upload va /compare-faces/compare uchun umumiy mantiq —
    ikkala endpoint bir xil javob qaytarishi uchun.
    """
    faces1, img1 = _detect_faces(img1)
    faces2, img2 = _detect_faces(img2)

    if not faces1 or not faces2:
        missing = [name for name, f in (("image1", faces1), ("image2", faces2)) if not f]
        return {"no_face": missing}

    emb1 = _largest_face(faces1).embedding
    emb2 = _largest_face(faces2).embedding

    sim = cosine_similarity(emb1, emb2)
    prob = round((sim + 1) / 2 * 100, 2)

    return {
        "similarity_score": round(sim, 4),
        "probability_percent": prob,
        "same_person": sim > 0.45,
    }


async def _finish_compare(
    img1: np.ndarray,
    img2: np.ndarray,
    *,
    db: AsyncSession,
    ctx: dict | None,
    request: Request,
    api_key: str | None,
    t0: float,
    snap_id: str,
    background_tasks: BackgroundTasks,
) -> dict:
    """Solishtirish + audit log + snapshot — ikkala endpoint uchun umumiy yakun."""
    # Yuz aniqlash ketma-ket, bitta thread'da: InsightFace modeli bo'lishilgan
    # holat saqlaydi, uni parallel chaqirmaymiz. Event loop esa bloklanmaydi.
    res = await asyncio.to_thread(_compare_result, img1, img2)
    latency = int((time.monotonic() - t0) * 1000)

    # Rasmlar yuz topilmagan holatda ham saqlanadi — logdan nima yuborilganini
    # ko'rib, nega yuz topilmaganini tekshirish uchun.
    if ctx is None or ctx.get("save_snapshots", True):
        background_tasks.add_task(_save_compare_snapshots, snap_id, img1, img2)

    if res is not None and "no_face" in res:
        missing = ", ".join(res["no_face"])
        await _log_compare(
            db, ctx=ctx, request=request, api_key=api_key,
            result="no_face", latency_ms=latency, request_id=snap_id,
            error_msg=f"Yuz topilmadi: {missing}",
        )
        raise HTTPException(status_code=400, detail=f"Yuz topilmadi: {missing}")

    await _log_compare(
        db, ctx=ctx, request=request, api_key=api_key,
        result="match" if res["same_person"] else "no_match",
        confidence=float(res["similarity_score"]),
        latency_ms=latency, request_id=snap_id,
    )
    return res


@router.post(
    "/compare-faces/upload",
    summary="Ikki fayl orqali yuzlarni solishtirish",
    description=(
        "Ikki yuklangan faylni (`file1`, `file2`) solishtirib o'xshashlikni qaytaradi.\n\n"
        "Rasmlar URL yoki base64 ko'rinishida bo'lsa — `POST /compare-faces/compare` "
        "endpointidan foydalaning (javob shakli bir xil).\n\n"
        "`x-api-key` yuborilsa so'rov audit logga shu loyiha nomidan yoziladi "
        "va `GET /logs` da ko'rinadi."
    ),
)
async def compare_faces_upload(
    request: Request,
    background_tasks: BackgroundTasks,
    file1: UploadFile = File(..., description="Birinchi rasm fayli"),
    file2: UploadFile = File(..., description="Ikkinchi rasm fayli"),
    x_api_key: str | None = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    snap_id = str(uuid.uuid4())
    ctx = await _optional_ctx(db, x_api_key)

    try:
        img1 = _img_from_upload(file1)
        img2 = _img_from_upload(file2)
    except HTTPException as e:
        await _log_compare(
            db, ctx=ctx, request=request, api_key=x_api_key,
            result="error", latency_ms=int((time.monotonic() - t0) * 1000),
            request_id=snap_id, error_msg=str(e.detail)[:200],
        )
        raise

    return await _finish_compare(
        img1, img2, db=db, ctx=ctx, request=request, api_key=x_api_key,
        t0=t0, snap_id=snap_id, background_tasks=background_tasks,
    )


@router.post(
    "/compare-faces/compare",
    summary="Ikki yuzni solishtirish (URL yoki base64)",
    description=(
        "Ikkita rasmni solishtirib o'xshashlikni qaytaradi. Fayl yuklash shart emas — "
        "rasmlar `https://` URL yoki base64 matn ko'rinishida yuboriladi.\n\n"
        "`image1` va `image2` maydonlarining har biri **mustaqil** — biri URL, "
        "ikkinchisi base64 bo'lishi mumkin:\n\n"
        "```json\n"
        "{\n"
        '  "image1": "https://example.com/passport.jpg",\n'
        '  "image2": "data:image/jpeg;base64,/9j/4AAQ..."\n'
        "}\n"
        "```\n\n"
        "**URL** — `http://` yoki `https://`. Ichki tarmoq manzillari (localhost, "
        "192.168.x.x va h.k.) SSRF himoyasi bilan rad etiladi.\n\n"
        "**base64** — `data:image/jpeg;base64,` prefiksi bilan ham, prefikssiz "
        "toza base64 ko'rinishida ham qabul qilinadi.\n\n"
        "Javob shakli `POST /compare-faces/upload` bilan bir xil. `x-api-key` "
        "yuborilsa so'rov audit logga shu loyiha nomidan yoziladi."
    ),
    responses={
        400: {"description": "Rasm yuklanmadi yoki yuz topilmadi"},
    },
)
async def compare_faces_by_source(
    body: CompareTwoImagesBody,
    request: Request,
    background_tasks: BackgroundTasks,
    x_api_key: str | None = Header(None),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    snap_id = str(uuid.uuid4())
    ctx = await _optional_ctx(db, x_api_key)

    try:
        # Tarmoqdan yuklash va dekod thread'da — event loop bloklanmasin.
        img1, img2 = await asyncio.gather(
            asyncio.to_thread(_img_from_str, body.image1.strip(), "image1"),
            asyncio.to_thread(_img_from_str, body.image2.strip(), "image2"),
        )
    except HTTPException as e:
        await _log_compare(
            db, ctx=ctx, request=request, api_key=x_api_key,
            result="error", latency_ms=int((time.monotonic() - t0) * 1000),
            request_id=snap_id, error_msg=str(e.detail)[:200],
        )
        raise

    return await _finish_compare(
        img1, img2, db=db, ctx=ctx, request=request, api_key=x_api_key,
        t0=t0, snap_id=snap_id, background_tasks=background_tasks,
    )


# ─── Face Inspect (all-in-one) ───────────────────────────────

async def _inspect_image(img_bgr: np.ndarray, db: AsyncSession, ctx: dict) -> dict:
    """Shared logic: detect → recognize → emotion."""
    faces, img_bgr = _detect_faces(img_bgr)
    if not faces:
        return {"face_detected": False}

    face = _largest_face(faces)
    query_emb = face.embedding
    threshold = ctx["threshold"]

    # Recognize: find best match in DB — faqat shu loyiha doirasida
    rows = await db.execute(
        text(_SCOPE_CTE + '''
            SELECT p.external_id, p.metadata, fe.embedding::text AS emb_text
            FROM face_embeddings fe
            JOIN persons p ON p.id = fe.person_id
            WHERE p.id IN (SELECT person_id FROM project_person_ids)
        '''),
        {"proj_id": ctx["project_id"]}
    )
    all_rows = rows.fetchall()

    recognized = False
    person_id = None
    confidence = None
    metadata = {}

    if all_rows:
        best_score = -1.0
        best_row = None
        for row in all_rows:
            stored = _parse_vec(row.emb_text)
            score = cosine_similarity(query_emb, stored)
            if score > best_score:
                best_score = score
                best_row = row
        if best_score >= threshold and best_row is not None:
            recognized = True
            person_id = best_row.external_id
            confidence = round(best_score, 4)
            metadata = best_row.metadata or {}

    # Emotion
    try:
        emotion_result = analyze_emotion_from_image_bgr(img_bgr)
    except Exception:
        emotion_result = {"dominant_emotion": "unknown", "emotion": {}}

    result = {
        "face_detected": True,
        "recognized": recognized,
        "emotion": emotion_result,
    }
    if recognized:
        result["person_id"] = person_id
        result["confidence"] = confidence
        result["metadata"] = metadata

    return result


@router.post(
    "/face-inspect",
    summary="To'liq yuz tekshiruvi (base64/URL)",
    description=(
        "Bitta so'rovda:\n"
        "1. Rasmdan yuzni topadi\n"
        "2. Bazada taniydi (recognize)\n"
        "3. His-tuyg'ularni tahlil qiladi\n\n"
        "**Request body:** `{\"image\": \"base64...\"}`"
    ),
)
async def face_inspect(
    body: ImageBody,
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    image = body.image
    if not image:
        raise HTTPException(status_code=400, detail="image maydoni kerak")

    ctx = await _get_context(db, x_api_key)
    try:
        img = load_image_from_source(image)
    except Exception:
        raise HTTPException(status_code=400, detail="Rasmni yuklab bo'lmadi")

    return await _inspect_image(img, db, ctx)


@router.post(
    "/face-inspect/upload",
    summary="To'liq yuz tekshiruvi (fayl yuklash)",
    description="Yuklangan fayl (jpg/png) dan detect + recognize + emotion bir so'rovda.",
)
async def face_inspect_upload(
    file: UploadFile = File(...),
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key)
    img = _img_from_upload(file)
    return await _inspect_image(img, db, ctx)


# ─── Check Face ───────────────────────────────────────────────

@router.post(
    "/check-face",
    summary="Yuz bazada bormi tekshirish",
    description=(
        "Rasmdan yuz embedding chiqarib, bazada mavjudligini tekshiradi.\n\n"
        "**Request body:** `{\"image\": \"base64...\"}`\n\n"
        "- `exists: true` — yuz topildi va bazada bor\n"
        "- `exists: false` — mos kelmadi"
    ),
)
async def check_face(
    body: ImageBody,
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    image = body.image
    if not image:
        raise HTTPException(status_code=400, detail="image maydoni kerak")

    ctx = await _get_context(db, x_api_key)
    threshold = ctx["threshold"]

    result = extract_embedding(image)
    if result is None:
        return {"exists": False, "face_detected": False}

    query_emb, _, _ = result

    rows = await db.execute(
        text(_SCOPE_CTE + '''
            SELECT p.external_id, fe.embedding::text AS emb_text
            FROM face_embeddings fe
            JOIN persons p ON p.id = fe.person_id
            WHERE p.id IN (SELECT person_id FROM project_person_ids)
        '''),
        {"proj_id": ctx["project_id"]}
    )
    best_score = -1.0
    best_person = None
    for row in rows.fetchall():
        stored = _parse_vec(row.emb_text)
        score = cosine_similarity(query_emb, stored)
        if score > best_score:
            best_score = score
            best_person = row.external_id

    if best_score >= threshold and best_person:
        return {
            "exists": True,
            "face_detected": True,
            "person_id": best_person,
            "confidence": round(best_score, 4),
        }

    return {"exists": False, "face_detected": True}


# ─── Stats ────────────────────────────────────────────────────

@router.get(
    "/stats",
    summary="Tashkilot statistikasi",
    description="Tashkilotdagi jami shaxslar, embedding va audit log sonini qaytaradi.",
)
async def get_stats(
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _get_context(db, x_api_key)

    persons_count = (await db.execute(
        text(_SCOPE_CTE + 'SELECT COUNT(*) FROM project_person_ids'),
        {"proj_id": ctx["project_id"]}
    )).scalar()

    embeddings_count = (await db.execute(
        text(_SCOPE_CTE + '''
            SELECT COUNT(*) FROM face_embeddings
            WHERE person_id IN (SELECT person_id FROM project_person_ids)
        '''),
        {"proj_id": ctx["project_id"]}
    )).scalar()

    logs_count = (await db.execute(
        text("SELECT COUNT(*) FROM audit_logs WHERE project_key = :pk"),
        {"pk": ctx["project_key"]}
    )).scalar()

    return {
        "project_key": ctx["project_key"],
        "persons": persons_count,
        "embeddings": embeddings_count,
        "audit_logs": logs_count,
    }


# ─── Enroll via file upload ───────────────────────────────────

@router.post(
    "/enroll/upload",
    summary="Yuz ro'yxatdan o'tkazish (fayl yuklash)",
    description=(
        "Multipart fayl yuklash orqali yuz ro'yxatdan o'tkazish.\n\n"
        "**Form fields:**\n"
        "- `file` — rasm fayli (jpg/png)\n"
        "- `person_id` — tashqi ID\n"
        "- `metadata` — JSON string (ixtiyoriy)"
    ),
)
async def enroll_upload(
    request: Request,
    file: UploadFile = File(...),
    person_id: str = Form(...),
    metadata: str = Form(default="{}"),
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key)

    img = _img_from_upload(file)
    # Convert to base64 for extract_embedding reuse
    import base64
    _, buf = cv2.imencode(".jpg", img)
    img_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()

    result = extract_embedding(img_b64)
    latency = int((time.monotonic() - t0) * 1000)

    if result is None:
        await write_audit_log(
            db,
            action="enroll", person_id=person_id,
            result="no_face", model=ctx["model"], detection_model=ctx["det_model"],
            latency_ms=latency, ip_address=_ip(request),
            api_key_prefix=_key_prefix(x_api_key),
            project_key=ctx["project_key"],
        )
        await db.commit()
        raise HTTPException(status_code=400, detail="Rasmda yuz topilmadi")

    embedding, quality, _ = result
    emb_str = "[" + ",".join(f"{x:.8f}" for x in embedding.tolist()) + "]"

    try:
        meta = json.loads(metadata)
    except Exception:
        meta = {}

    person_row = (await db.execute(
        text('SELECT id FROM persons WHERE external_id = :eid'),
        {"eid": person_id}
    )).fetchone()

    if person_row:
        pid = person_row.id
        # Yangi vektor QO'SHAMIZ (ko'p-vektor dizayn) — boshqa loyihaning
        # mavjud vektorini UPDATE bilan yozib yubormaymiz.
        await db.execute(
            text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
            {"pid": pid, "q": float(quality)}
        )
        action_result = "vector_added"
    else:
        pid = uuid.uuid4()
        await db.execute(
            text("INSERT INTO persons (id, external_id, metadata) VALUES (:id, :eid, CAST(:meta AS jsonb))"),
            {"id": pid, "eid": person_id, "meta": json.dumps(meta)}
        )
        await db.execute(
            text(f"INSERT INTO face_embeddings (person_id, embedding, quality) VALUES (:pid, '{emb_str}'::vector, :q)"),
            {"pid": pid, "q": float(quality)}
        )
        action_result = "enrolled"

    # Personni shu loyihaga bog'laymiz — aks holda keyingi identify uni topmaydi
    await db.execute(
        text("INSERT INTO project_persons (project_id, person_id) VALUES (CAST(:proj_id AS uuid), :pid) ON CONFLICT DO NOTHING"),
        {"proj_id": ctx["project_id"], "pid": pid}
    )

    await write_audit_log(
        db,
        action="enroll", person_id=person_id,
        result=action_result, confidence=float(quality),
        model=ctx["model"], detection_model=ctx["det_model"],
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
    )
    await db.commit()

    return {
        "success": True,
        "person_id": person_id,
        "quality": round(float(quality), 4),
        "result": action_result,
        "message": "Yuz muvaffaqiyatli saqlandi",
    }


# ─── Recognize via file upload ────────────────────────────────

@router.post(
    "/recognize/upload",
    summary="Yuzni aniqlash (fayl yuklash)",
    description=(
        "Yuklangan fayl orqali 1:N aniqlash.\n\n"
        "**Form fields:**\n"
        "- `file` — rasm fayli (jpg/png)\n"
        "- `top_k` — natijalar soni (default: 1, maks: 10)\n"
        "- `dept_slug` — bo'lim slug (ixtiyoriy)"
    ),
)
async def recognize_upload(
    request: Request,
    file: UploadFile = File(...),
    top_k: int = Form(default=1),
    dept_slug: str = Form(default=""),
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.monotonic()
    ctx = await _get_context(db, x_api_key)
    threshold = ctx["threshold"]

    img = _img_from_upload(file)
    import base64
    _, buf = cv2.imencode(".jpg", img)
    img_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()

    result = extract_embedding(img_b64)
    if result is None:
        return {"found": False, "face_detected": False, "matches": []}

    query_emb, _, _ = result
    top_k = min(max(top_k, 1), 10)

    dept_filter = dept_slug.strip() if dept_slug else None
    if dept_filter:
        rows = await db.execute(
            text(_SCOPE_CTE + '''
                SELECT p.external_id, p.metadata, fe.embedding::text AS emb_text
                FROM face_embeddings fe
                JOIN persons p ON p.id = fe.person_id
                JOIN division_persons dp ON dp.person_id = p.id
                JOIN divisions d ON d.id = dp.division_id
                WHERE d.slug = :dept
                AND p.id IN (SELECT person_id FROM project_person_ids)
            '''),
            {"dept": dept_filter, "proj_id": ctx["project_id"]}
        )
    else:
        rows = await db.execute(
            text(_SCOPE_CTE + '''
                SELECT p.external_id, p.metadata, fe.embedding::text AS emb_text
                FROM face_embeddings fe
                JOIN persons p ON p.id = fe.person_id
                WHERE p.id IN (SELECT person_id FROM project_person_ids)
            '''),
            {"proj_id": ctx["project_id"]}
        )

    all_candidates = rows.fetchall()
    scored = []
    for row in all_candidates:
        stored = _parse_vec(row.emb_text)
        conf = float(cosine_similarity(query_emb, stored))
        scored.append((conf, row.external_id, row.metadata or {}))

    scored.sort(key=lambda x: x[0], reverse=True)
    matches = []
    for conf, ext_id, meta in scored[:top_k]:
        if conf >= threshold:
            matches.append({"person_id": ext_id, "confidence": round(conf, 4), "metadata": meta})

    await write_audit_log(
        db,
        action="identify", person_id=matches[0]["person_id"] if matches else None,
        result="found" if matches else "not_found",
        confidence=matches[0]["confidence"] if matches else None,
        model=ctx["model"],
        latency_ms=int((time.monotonic() - t0) * 1000),
        ip_address=_ip(request), api_key_prefix=_key_prefix(x_api_key),
        project_key=ctx["project_key"],
    )
    await db.commit()

    return {
        "found": len(matches) > 0,
        "face_detected": True,
        "matches": matches,
    }
