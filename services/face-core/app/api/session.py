"""
Session-based WebSocket verification.

Flow:
  1. POST /sessions          — image yuklash, embedding Redis ga saqlanadi (TTL 10 daq)
  2. WS  /session/ws         — session_id orqali real-vaqt solishtirish
  3. DELETE /sessions/{id}   — sessiyani o'chirish

Har sessiya o'z UID bilan izolyatsiyalangan →
bir vaqtda ko'p klient adashmaydi.
"""
import asyncio
import json
import uuid
import numpy as np

from fastapi import APIRouter, Header, HTTPException, Query, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import text

from app.core.face_engine import extract_embedding
from app.core.logger import get_redis
from app.db.database import get_db

router = APIRouter(tags=["Sessions"])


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
    }

SESSION_TTL   = 600   # 10 daqiqa
SESSION_PREFIX = "face_session:"


def _emb_to_str(emb: np.ndarray) -> str:
    return json.dumps(emb.tolist())


def _str_to_emb(s: str) -> np.ndarray:
    return np.array(json.loads(s), dtype=np.float32)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom > 0 else 0.0


# ─── POST /sessions ────────────────────────────────────────────
@router.post("/sessions", status_code=201)
async def create_session(
    body: dict,
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Sessiya yaratish.
    Body:
      image      — base64 data URI yoki https:// URL (majburiy)
      session_id — mijoz berishi mumkin; bo'lmasa server generate qiladi
    """
    ctx = await _get_context(db, x_api_key)

    image = body.get("image") or body.get("photo")
    if not image:
        raise HTTPException(400, "image maydoni kerak (base64 yoki URL)")

    session_id = str(body.get("session_id") or uuid.uuid4())

    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(None, extract_embedding, image)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if result is None:
        raise HTTPException(400, "Rasmda yuz aniqlanmadi")

    embedding, quality, metrics = result
    quality = round(float(quality), 4)

    # Redis ga saqlash
    r = await get_redis()
    key = SESSION_PREFIX + session_id
    await r.hset(key, mapping={
        "embedding":  _emb_to_str(embedding),
        "quality":    str(quality),
        "project_id": ctx["project_id"],
        "threshold":  str(ctx["threshold"]),
        "api_key":    x_api_key,
    })
    await r.expire(key, SESSION_TTL)

    return {
        "session_id":  session_id,
        "quality":     quality,
        "quality_label": "yuqori" if quality >= 0.7 else "o'rta" if quality >= 0.5 else "past",
        "metrics":     metrics,
        "expires_in":  SESSION_TTL,
        "ws_url":      f"/session/ws?session_id={session_id}&api_key={x_api_key}",
    }


# ─── DELETE /sessions/{session_id} ────────────────────────────
@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str, x_api_key: str = Header(...)):
    r = await get_redis()
    await r.delete(SESSION_PREFIX + session_id)


# ─── GET /sessions/{session_id} ───────────────────────────────
@router.get("/sessions/{session_id}")
async def get_session(session_id: str, x_api_key: str = Header(...)):
    r = await get_redis()
    key = SESSION_PREFIX + session_id
    ttl = await r.ttl(key)
    if ttl <= 0:
        raise HTTPException(404, "Sessiya topilmadi yoki muddati tugagan")
    quality = await r.hget(key, "quality")
    return {
        "session_id": session_id,
        "quality":    float(quality or 0),
        "expires_in": ttl,
    }


# ─── WS /session/ws ───────────────────────────────────────────
@router.websocket("/session/ws")
async def session_ws(
    websocket: WebSocket,
    session_id: str = Query(...),
    api_key:    str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Session-based real-vaqt solishtirish.

    Yuborish: base64 rasm (text)
    Qabul qilish:
      {status: "match"|"no_match"|"no_face"|"session_expired",
       confidence: float, session_id: str}
    """
    # API key tekshirish
    try:
        ctx = await _get_context(db, api_key)
    except HTTPException as e:
        await websocket.close(code=4401, reason=e.detail)
        return

    # Sessiya tekshirish
    r = await get_redis()
    key = SESSION_PREFIX + session_id
    session_data = await r.hgetall(key)

    if not session_data:
        await websocket.close(code=4404, reason="Sessiya topilmadi")
        return

    ref_embedding = _str_to_emb(session_data["embedding"])
    threshold     = float(session_data.get("threshold", ctx["threshold"]))

    await websocket.accept()
    loop = asyncio.get_event_loop()

    try:
        while True:
            try:
                img_data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping", "session_id": session_id})
                continue

            # Muddati tekshirish
            ttl = await r.ttl(key)
            if ttl <= 0:
                await websocket.send_json({"status": "session_expired", "session_id": session_id})
                break

            # Embedding extraction
            try:
                result = await loop.run_in_executor(None, extract_embedding, img_data)
            except Exception:
                await websocket.send_json({"status": "error", "session_id": session_id})
                continue

            if result is None:
                await websocket.send_json({"status": "no_face", "session_id": session_id})
                continue

            live_emb, live_quality, _ = result
            confidence = _cosine(ref_embedding, live_emb)

            matched = confidence >= threshold
            await websocket.send_json({
                "status":     "match" if matched else "no_match",
                "confidence": round(confidence, 4),
                "threshold":  threshold,
                "quality":    round(float(live_quality), 4),
                "session_id": session_id,
                "expires_in": ttl,
            })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[session_ws ERROR] {e}")
