"""
Log API:
  GET  /logs          - paginated query from audit_logs
  GET  /logs/stats    - summary stats
  WS   /logs/stream   - real-time WebSocket feed (subscribe to Redis channel)
"""
import asyncio
import json
from typing import Optional

import jwt as pyjwt
import redis.asyncio as aioredis
from fastapi import APIRouter, Header, HTTPException, Query, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.db.database import get_db
from app.core.logger import get_redis
from app.config import settings

router = APIRouter(prefix="/logs", tags=["Logs"])


async def _resolve_auth(
    db: AsyncSession,
    api_key: Optional[str],
    authorization: Optional[str],
) -> dict:
    """Resolve caller identity. Returns dict with is_admin and project_key."""
    # Try Bearer JWT (admin — sees all logs)
    if authorization and authorization.startswith("Bearer "):
        import jwt as pyjwt
        from app.config import settings as app_settings
        try:
            payload = pyjwt.decode(authorization[7:], app_settings.JWT_SECRET, algorithms=["HS256"])
            return {"is_admin": True, "project_key": None}
        except Exception:
            pass

    # Project key — sees only its project's logs
    if not api_key:
        raise HTTPException(status_code=401, detail="API key yoki token talab qilinadi")

    proj = (await db.execute(
        text("SELECT id, key FROM projects WHERE key = :key AND is_active = true"),
        {"key": api_key}
    )).fetchone()
    if not proj:
        raise HTTPException(status_code=401, detail="API key yaroqsiz")
    return {"is_admin": False, "project_key": proj.key}


# ─── REST: Paginated log query ────────────────────────────────

@router.get("")
async def get_logs(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    action: Optional[str] = Query(None),
    result: Optional[str] = Query(None),
    person_id: Optional[str] = Query(None),
    dept_slug: Optional[str] = Query(None),
    project_key: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    auth = await _resolve_auth(db, x_api_key, authorization)

    filters = []
    params: dict = {"limit": limit, "offset": offset}

    # Project key: automatically scoped to its own logs
    if not auth["is_admin"]:
        filters.append("project_key = :pk")
        params["pk"] = auth["project_key"]

    if action:
        filters.append("action = :action")
        params["action"] = action
    if result:
        filters.append("result = :result")
        params["result"] = result
    if person_id:
        filters.append("person_id = :person_id")
        params["person_id"] = person_id
    if dept_slug:
        filters.append("dept_slug = :dept_slug")
        params["dept_slug"] = dept_slug
    if project_key:
        filters.append("project_key = :project_key")
        params["project_key"] = project_key
    if date_from:
        filters.append("created_at >= :date_from")
        params["date_from"] = date_from
    if date_to:
        filters.append("created_at <= :date_to")
        params["date_to"] = date_to

    where = ("WHERE " + " AND ".join(filters)) if filters else ""
    rows = await db.execute(
        text(f"""
            SELECT id, project_key, action, person_id, dept_slug, result, confidence,
                   model, detection_model, latency_ms, ip_address,
                   api_key_prefix, request_id, error_msg, created_at
            FROM audit_logs
            {where}
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """),
        params
    )

    count_row = await db.execute(
        text(f"SELECT COUNT(*) FROM audit_logs {where}"),
        {k: v for k, v in params.items() if k not in ("limit", "offset")}
    )
    total = count_row.scalar()

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": [
            {
                "id": r.id,
                "project_key": r.project_key,
                "action": r.action,
                "person_id": r.person_id,
                "dept_slug": r.dept_slug,
                "result": r.result,
                "confidence": r.confidence,
                "model": r.model,
                "detection_model": r.detection_model,
                "latency_ms": r.latency_ms,
                "ip_address": r.ip_address,
                "api_key_prefix": r.api_key_prefix,
                "request_id": str(r.request_id),
                "error_msg": r.error_msg,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows.fetchall()
        ],
    }


# ─── REST: Stats ──────────────────────────────────────────────

@router.get(
    "/stats",
    summary="Audit log statistikasi",
    description=(
        "Tashkilotning yuz tanish operatsiyalari bo'yicha to'liq statistika.\n\n"
        "- `totals` — jami, muvaffaqiyatli, rad etilgan so'rovlar\n"
        "- `by_action` — enroll/verify/identify breakdown (hit rate, latency)\n"
        "- `top_persons` — eng ko'p tanilgan 10 ta shaxs\n"
        "- `hourly` — soatlar bo'yicha faollik (0–23)\n"
        "- `daily` — kunlik grafik (enroll/verify/identify ajratilgan)\n"
        "- `performance` — o'rtacha latency va eng sekin so'rovlar\n"
        "- `breakdown` — action+result kombinatsiyasi bo'yicha to'liq ro'yxat\n\n"
        "`days` parametri bilan davr o'zgartiriladi (1–365, default: 30)."
    ),
)
async def get_stats(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    days: int = Query(30, ge=1, le=365),
):
    auth = await _resolve_auth(db, x_api_key, authorization)

    if auth["is_admin"]:
        scope_filter = ""
        params: dict = {"days": days, "tz": settings.STATS_TIMEZONE}
    else:
        scope_filter = "AND project_key = :pk"
        params = {"pk": auth["project_key"], "days": days, "tz": settings.STATS_TIMEZONE}

    # ── 1. Umumiy raqamlar ────────────────────────────────────
    t = (await db.execute(
        text(f"""
            SELECT
                COUNT(*)                                                          AS total,
                COUNT(*) FILTER (WHERE result NOT IN
                    ('no_face','spoof','error','rate_limit','quota_exceeded'))    AS success,
                COUNT(*) FILTER (WHERE result IN
                    ('match','found','enrolled','vector_added'))                  AS recognized,
                COUNT(DISTINCT person_id) FILTER (
                    WHERE person_id IS NOT NULL
                      AND result IN ('match','found','enrolled','vector_added')
                )                                                                 AS unique_persons,
                COUNT(*) FILTER (WHERE result = 'spoof')                         AS spoof,
                COUNT(*) FILTER (WHERE result = 'no_face')                       AS no_face,
                COUNT(*) FILTER (WHERE result IN
                    ('error','rate_limit','quota_exceeded'))                      AS errors,
                COUNT(*) FILTER (WHERE action = 'enroll')                        AS enroll_total,
                COUNT(*) FILTER (WHERE action = 'verify')                        AS verify_total,
                COUNT(*) FILTER (WHERE action = 'identify')                      AS identify_total,
                COUNT(*) FILTER (WHERE action = 'verify'   AND result = 'match') AS verify_match,
                COUNT(*) FILTER (WHERE action = 'identify' AND result = 'found') AS identify_found,
                AVG(latency_ms)                                                   AS avg_latency,
                AVG(latency_ms) FILTER (WHERE action = 'enroll')                 AS enroll_latency,
                AVG(latency_ms) FILTER (WHERE action = 'verify')                 AS verify_latency,
                AVG(latency_ms) FILTER (WHERE action = 'identify')               AS identify_latency,
                AVG(confidence) FILTER (WHERE confidence IS NOT NULL)             AS avg_confidence
            FROM audit_logs
            WHERE created_at >= NOW() - make_interval(days => :days)
            {scope_filter}
        """),
        params,
    )).fetchone()

    total = t.total or 0
    success = t.success or 0

    def _pct(part, whole):
        return round(part / whole * 100, 1) if whole else 0.0

    def _ms(val):
        return round(float(val), 1) if val else None

    # ── 2. Action + result breakdown ──────────────────────────
    breakdown_rows = (await db.execute(
        text(f"""
            SELECT action, result,
                   COUNT(*)        AS count,
                   AVG(latency_ms) AS avg_latency,
                   AVG(confidence) AS avg_confidence
            FROM audit_logs
            WHERE created_at >= NOW() - make_interval(days => :days)
            {scope_filter}
            GROUP BY action, result
            ORDER BY action, count DESC
        """),
        params,
    )).fetchall()

    # ── 3. Top shaxslar ───────────────────────────────────────
    top_rows = (await db.execute(
        text(f"""
            SELECT person_id,
                   COUNT(*)        AS hit_count,
                   AVG(confidence) AS avg_confidence,
                   MAX(created_at) AS last_seen
            FROM audit_logs
            WHERE person_id IS NOT NULL
              AND result IN ('found','match','enrolled','vector_added')
              AND created_at >= NOW() - make_interval(days => :days)
            {scope_filter}
            GROUP BY person_id
            ORDER BY hit_count DESC
            LIMIT 10
        """),
        params,
    )).fetchall()

    # ── 4. Soatlik taqsimot (mahalliy vaqt zonasida) ──────────
    hourly_rows = (await db.execute(
        text(f"""
            SELECT EXTRACT(HOUR FROM created_at AT TIME ZONE :tz)::int AS hour,
                   COUNT(*) AS count
            FROM audit_logs
            WHERE created_at >= NOW() - make_interval(days => :days)
            {scope_filter}
            GROUP BY hour
            ORDER BY hour
        """),
        params,
    )).fetchall()

    # ── 5. Kunlik grafik ──────────────────────────────────────
    # unique_users: har bir kunda nechta FARQLI person_id face check dan o'tgan
    # (faqat muvaffaqiyatli natijalar: match/found/enrolled).
    # Kun chegaralari mahalliy vaqt zonasida (STATS_TIMEZONE); log bo'lmagan
    # kunlar generate_series bilan nol qilib to'ldiriladi — grafikda bo'sh
    # kunlar ham ko'rinadi.
    daily_rows = (await db.execute(
        text(f"""
            WITH agg AS (
                SELECT (created_at AT TIME ZONE :tz)::date AS day,
                       COUNT(*)                                          AS total,
                       COUNT(*) FILTER (WHERE action = 'enroll')        AS enroll,
                       COUNT(*) FILTER (WHERE action = 'verify')        AS verify,
                       COUNT(*) FILTER (WHERE action = 'identify')      AS identify,
                       COUNT(DISTINCT person_id) FILTER (
                           WHERE person_id IS NOT NULL
                             AND result IN ('match','found','enrolled','vector_added')
                       ) AS unique_users
                FROM audit_logs
                WHERE created_at >= NOW() - make_interval(days => :days)
                {scope_filter}
                GROUP BY day
            )
            SELECT s.day::date                    AS day,
                   COALESCE(a.total, 0)           AS total,
                   COALESCE(a.enroll, 0)          AS enroll,
                   COALESCE(a.verify, 0)          AS verify,
                   COALESCE(a.identify, 0)        AS identify,
                   COALESCE(a.unique_users, 0)    AS unique_users
            FROM generate_series(
                     (NOW() AT TIME ZONE :tz)::date - (:days - 1),
                     (NOW() AT TIME ZONE :tz)::date,
                     interval '1 day'
                 ) AS s(day)
            LEFT JOIN agg a ON a.day = s.day::date
            ORDER BY s.day
        """),
        params,
    )).fetchall()

    # ── 6. Eng sekin so'rovlar ────────────────────────────────
    slow_rows = (await db.execute(
        text(f"""
            SELECT action, person_id, latency_ms, result, created_at
            FROM audit_logs
            WHERE latency_ms IS NOT NULL
              AND created_at >= NOW() - make_interval(days => :days)
            {scope_filter}
            ORDER BY latency_ms DESC
            LIMIT 5
        """),
        params,
    )).fetchall()

    return {
        "scope":       auth["project_key"] or "all",
        "period_days": days,

        "totals": {
            "all":              total,
            # success — so'rov texnik bajarildi (not_found/no_match ham kiradi)
            "success":          success,
            "success_rate":     _pct(success, total),
            # recognized — haqiqatan tanildi/mos keldi/saqlandi
            "recognized":       t.recognized or 0,
            "recognition_rate": _pct(t.recognized or 0, total),
            # davr bo'yicha noyob shaxslar (kunlik yig'indi EMAS)
            "unique_persons":   t.unique_persons or 0,
            "spoof":            t.spoof or 0,
            "no_face":          t.no_face or 0,
            "errors":           t.errors or 0,
        },

        "by_action": {
            "enroll": {
                "total":          t.enroll_total or 0,
                "avg_latency_ms": _ms(t.enroll_latency),
            },
            "verify": {
                "total":          t.verify_total or 0,
                "match":          t.verify_match or 0,
                "match_rate":     _pct(t.verify_match or 0, t.verify_total or 0),
                "avg_latency_ms": _ms(t.verify_latency),
            },
            "identify": {
                "total":          t.identify_total or 0,
                "found":          t.identify_found or 0,
                "found_rate":     _pct(t.identify_found or 0, t.identify_total or 0),
                "avg_latency_ms": _ms(t.identify_latency),
            },
        },

        "performance": {
            "avg_latency_ms":  _ms(t.avg_latency),
            "avg_confidence":  round(float(t.avg_confidence), 4) if t.avg_confidence else None,
            "slowest_requests": [
                {
                    "action":     r.action,
                    "person_id":  r.person_id,
                    "result":     r.result,
                    "latency_ms": r.latency_ms,
                    "at":         r.created_at.isoformat(),
                }
                for r in slow_rows
            ],
        },

        "top_persons": [
            {
                "person_id":      r.person_id,
                "hit_count":      r.hit_count,
                "avg_confidence": round(float(r.avg_confidence), 4) if r.avg_confidence else None,
                "last_seen":      r.last_seen.isoformat() if r.last_seen else None,
            }
            for r in top_rows
        ],

        "hourly": [
            {"hour": r.hour, "count": r.count}
            for r in hourly_rows
        ],

        "daily": [
            {
                "day":          str(r.day),
                "total":        r.total,
                "enroll":       r.enroll,
                "verify":       r.verify,
                "identify":     r.identify,
                "unique_users": r.unique_users or 0,
            }
            for r in daily_rows
        ],

        "breakdown": [
            {
                "action":         r.action,
                "result":         r.result,
                "count":          r.count,
                "avg_latency_ms": _ms(r.avg_latency),
                "avg_confidence": round(float(r.avg_confidence), 4) if r.avg_confidence else None,
            }
            for r in breakdown_rows
        ],
    }


# ─── REST: Clear logs ────────────────────────────────────────

@router.delete("")
async def clear_logs(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Barcha loglarni tozalash. Admin — hammasi, project key — faqat o'ziniki."""
    auth = await _resolve_auth(db, x_api_key, authorization)

    snapshots_deleted = 0
    files_deleted = 0

    if auth["is_admin"]:
        # Snapshot fayllarini diskdan o'chiramiz
        snap_rows = (await db.execute(
            text("SELECT ref_photo, live_photo FROM compare_snapshots")
        )).fetchall()
        for row in snap_rows:
            for path in [row.ref_photo, row.live_photo]:
                if path and path.startswith("/snapshots/"):
                    try:
                        import os as _os
                        _os.remove(f"/app{path}")
                        files_deleted += 1
                    except OSError:
                        pass

        snap_result = await db.execute(text("DELETE FROM compare_snapshots"))
        snapshots_deleted = snap_result.rowcount
        result = await db.execute(text("DELETE FROM audit_logs"))
    else:
        result = await db.execute(
            text("DELETE FROM audit_logs WHERE project_key = :pk"),
            {"pk": auth["project_key"]},
        )
    await db.commit()
    return {"deleted": result.rowcount, "snapshots_deleted": snapshots_deleted, "files_deleted": files_deleted}


# ─── WebSocket: Real-time stream ─────────────────────────────

@router.websocket("/stream")
async def log_stream(
    websocket: WebSocket,
    api_key: Optional[str] = Query(None),
    token: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # JWT ni cookie'dan ham o'qiymiz (admin dashboard uchun)
    if not token:
        token = websocket.cookies.get("access_token")
    try:
        auth = await _resolve_auth(db, api_key, f"Bearer {token}" if token else None)
    except HTTPException:
        await websocket.close(code=4001)
        return

    await websocket.accept()

    r = await get_redis()
    # Admin: global channel; project key: project channel
    if auth["is_admin"]:
        channel = settings.LOG_REDIS_CHANNEL
    else:
        channel = f"{settings.LOG_REDIS_CHANNEL}:project:{auth['project_key']}"

    pubsub = r.pubsub()
    await pubsub.subscribe(channel)

    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                await websocket.send_text(message["data"])
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
