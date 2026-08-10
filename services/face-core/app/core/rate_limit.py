"""
Redis-based rate limiting:
- Per-org per-minute: max 60 requests/minute
- Per-org monthly quota: checked against organizations.quota_used
"""
from datetime import datetime
from fastapi import HTTPException
from app.core.logger import get_redis


MAX_PER_MINUTE = 60  # requests per minute per org


async def check_rate_limit(org_id: str, org_slug: str, quota_used: int, quota_monthly: int) -> None:
    """
    Check both per-minute rate limit and monthly quota.
    Raises HTTPException 429 if either is exceeded.
    """
    # Monthly quota check
    if quota_used >= quota_monthly:
        raise HTTPException(
            status_code=429,
            detail=f"Oylik quota tugadi ({quota_used}/{quota_monthly}). Plan yangilang.",
            headers={"X-Quota-Remaining": "0", "X-Quota-Monthly": str(quota_monthly)},
        )

    # Per-minute rate limit via Redis
    try:
        r = await get_redis()
        now = datetime.utcnow()
        minute_key = f"rate:{org_id}:{now.strftime('%Y%m%d_%H%M')}"

        count = await r.incr(minute_key)
        if count == 1:
            await r.expire(minute_key, 70)  # 70s TTL (1 minute + buffer)

        remaining_monthly = max(0, quota_monthly - quota_used)

        if count > MAX_PER_MINUTE:
            raise HTTPException(
                status_code=429,
                detail=f"Daqiqada {MAX_PER_MINUTE} ta so'rovdan oshib ketdi. Biroz kuting.",
                headers={
                    "X-RateLimit-Limit": str(MAX_PER_MINUTE),
                    "X-RateLimit-Remaining": "0",
                    "X-Quota-Remaining": str(remaining_monthly),
                },
            )
    except HTTPException:
        raise
    except Exception:
        # Redis unavailable — don't block requests, just skip rate limiting
        pass
