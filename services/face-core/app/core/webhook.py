"""
Webhook system: fire HTTP POST to org's configured webhook_url after each API event.
- Retries: 3 attempts with 1s, 5s, 15s delays
- HMAC-SHA256 signature in X-FaceID-Signature header
- Fires as background asyncio task (non-blocking)
"""
import asyncio
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Optional

import httpx


async def fire_webhook(
    webhook_url: str,
    event: str,
    org_slug: str,
    data: dict,
    webhook_secret: Optional[str] = None,
) -> None:
    """
    Send webhook POST request with retry logic.
    Should be called via asyncio.create_task() to be non-blocking.
    """
    payload = {
        "event": event,
        "org_slug": org_slug,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }
    body = json.dumps(payload)

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "FaceID-Platform/1.0",
        "X-FaceID-Event": event,
    }

    if webhook_secret:
        sig = hmac.new(
            webhook_secret.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        headers["X-FaceID-Signature"] = f"sha256={sig}"

    delays = [1, 5, 15]
    async with httpx.AsyncClient(timeout=10) as client:
        for attempt, delay in enumerate(delays):
            try:
                resp = await client.post(webhook_url, content=body, headers=headers)
                if resp.status_code < 500:
                    return  # Success or client error (don't retry 4xx)
            except Exception:
                pass
            if attempt < len(delays) - 1:
                await asyncio.sleep(delay)


def schedule_webhook(
    settings: dict,
    event: str,
    org_slug: str,
    data: dict,
) -> None:
    """
    Schedule webhook if org has webhook_url configured.
    Call this synchronously — it creates an asyncio background task.
    """
    webhook_url = settings.get("webhook_url")
    if not webhook_url:
        return
    webhook_secret = settings.get("webhook_secret")
    asyncio.create_task(
        fire_webhook(webhook_url, event, org_slug, data, webhook_secret)
    )
