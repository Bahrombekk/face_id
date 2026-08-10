"""
Login brute-force protection using Redis.
Limits: 5 attempts per IP per 15 minutes, 10 attempts per username per 15 minutes.
"""
import redis.asyncio as redis
from fastapi import HTTPException
from app.config import settings

_redis: redis.Redis | None = None

MAX_ATTEMPTS_PER_IP = 5
MAX_ATTEMPTS_PER_USER = 10
WINDOW_SECONDS = 900  # 15 minutes


async def _get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


async def check_login_rate_limit(client_ip: str, username: str) -> None:
    r = await _get_redis()

    ip_key = f"login_rate:ip:{client_ip}"
    user_key = f"login_rate:user:{username}"

    ip_count = await r.get(ip_key)
    if ip_count and int(ip_count) >= MAX_ATTEMPTS_PER_IP:
        ttl = await r.ttl(ip_key)
        raise HTTPException(
            status_code=429,
            detail=f"Juda ko'p urinish. {ttl} soniyadan keyin qayta urinib ko'ring."
        )

    user_count = await r.get(user_key)
    if user_count and int(user_count) >= MAX_ATTEMPTS_PER_USER:
        ttl = await r.ttl(user_key)
        raise HTTPException(
            status_code=429,
            detail=f"Bu foydalanuvchi uchun juda ko'p urinish. {ttl} soniyadan keyin qayta urinib ko'ring."
        )

    pipe = r.pipeline()
    pipe.incr(ip_key)
    pipe.expire(ip_key, WINDOW_SECONDS)
    pipe.incr(user_key)
    pipe.expire(user_key, WINDOW_SECONDS)
    await pipe.execute()
