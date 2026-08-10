from typing import Optional
from fastapi import Cookie, Header, HTTPException
from jose import jwt, JWTError
from app.config import settings


def get_current_user(
    authorization: Optional[str] = Header(None),
    access_token: Optional[str] = Cookie(None),
):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    elif access_token:
        token = access_token

    if not token:
        raise HTTPException(status_code=401, detail="Token kerak")
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        # Role da'vosisiz token eng kam huquqli bo'ladi (admin EMAS)
        return {
            "id": payload.get("sub"),
            "role": payload.get("role") or "viewer",
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Token yaroqsiz")
