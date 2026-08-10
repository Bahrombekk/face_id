"""
Audit logger: writes to audit_logs table + publishes to Redis for real-time streaming.
Simplified for single-org architecture — no org_id/org_slug.
"""
import json
import uuid
from datetime import datetime
from typing import Optional

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.config import settings

_redis: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


async def write_audit_log(
    db: AsyncSession,
    *,
    action: str,
    person_id: Optional[str] = None,
    dept_slug: Optional[str] = None,
    result: str,
    confidence: Optional[float] = None,
    model: Optional[str] = None,
    detection_model: Optional[str] = None,
    latency_ms: Optional[int] = None,
    ip_address: Optional[str] = None,
    api_key_prefix: Optional[str] = None,
    error_msg: Optional[str] = None,
    project_key: Optional[str] = None,
    request_id: Optional[str] = None,
) -> None:
    request_id = request_id or str(uuid.uuid4())
    now = datetime.utcnow()

    await db.execute(
        text("""
            INSERT INTO audit_logs (
                action, person_id, dept_slug,
                result, confidence, model, detection_model,
                latency_ms, ip_address, api_key_prefix, request_id,
                error_msg, project_key, created_at
            ) VALUES (
                :action, :person_id, :dept_slug,
                :result, :confidence, :model, :detection_model,
                :latency_ms, :ip_address, :api_key_prefix, CAST(:request_id AS uuid),
                :error_msg, :project_key, :created_at
            )
        """),
        {
            "action": action, "person_id": person_id, "dept_slug": dept_slug,
            "result": result, "confidence": confidence,
            "model": model, "detection_model": detection_model,
            "latency_ms": latency_ms, "ip_address": ip_address,
            "api_key_prefix": api_key_prefix, "request_id": request_id,
            "error_msg": error_msg, "project_key": project_key, "created_at": now,
        }
    )

    # Publish to Redis for real-time WebSocket streaming
    try:
        r = await get_redis()
        payload = json.dumps({
            "request_id": request_id,
            "project_key": project_key,
            "action": action,
            "person_id": person_id,
            "dept_slug": dept_slug,
            "result": result,
            "confidence": confidence,
            "latency_ms": latency_ms,
            "created_at": now.isoformat(),
        })
        # Global channel (admin dashboard)
        await r.publish(settings.LOG_REDIS_CHANNEL, payload)
        # Project-specific channel
        if project_key:
            await r.publish(f"{settings.LOG_REDIS_CHANNEL}:project:{project_key}", payload)
    except Exception:
        pass  # Redis failure must not break the request
