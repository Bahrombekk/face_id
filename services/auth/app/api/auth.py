from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.database import get_db
from app.models.admin import Admin
from app.config import settings
from app.core.security import (
    verify_password, hash_password,
    create_access_token, create_refresh_token, decode_token,
    get_current_user,
)
from app.schemas.auth import (
    LoginRequest,
    AdminCreate, AdminOut,
    PasswordChangeRequest,
)
from app.core.rate_limit import check_login_rate_limit


def _set_auth_cookies(response: JSONResponse, access_token: str, refresh_token: str) -> None:
    cookie_kwargs = {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.COOKIE_SECURE,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.set_cookie(
        "access_token", access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **cookie_kwargs,
    )
    response.set_cookie(
        "refresh_token", refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        **cookie_kwargs,
    )


def _clear_auth_cookies(response: JSONResponse) -> None:
    cookie_kwargs = {"path": "/", "httponly": True, "samesite": "lax"}
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.delete_cookie("access_token", **cookie_kwargs)
    response.delete_cookie("refresh_token", **cookie_kwargs)

router = APIRouter(prefix="/auth", tags=["Auth"])


# ─── Login ───────────────────────────────────────────────────

@router.post("/login")
async def login(body: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    client_ip = request.headers.get("x-real-ip", request.client.host if request.client else "unknown")
    await check_login_rate_limit(client_ip, body.username)

    result = await db.execute(
        select(Admin).where(Admin.username == body.username, Admin.is_active == True)
    )
    admin = result.scalar_one_or_none()

    if not admin or not verify_password(body.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Username yoki parol noto'g'ri")

    admin.last_login_at = datetime.utcnow()
    await db.commit()

    payload = {"sub": str(admin.id), "role": admin.role}
    access_token = create_access_token(payload)
    refresh_token = create_refresh_token(payload)

    response = JSONResponse(content={
        "role": admin.role,
        "username": admin.username,
    })
    _set_auth_cookies(response, access_token, refresh_token)
    return response


# ─── Token yangilash ─────────────────────────────────────────

@router.post("/refresh")
async def refresh(request: Request, db: AsyncSession = Depends(get_db)):
    rt = request.cookies.get("refresh_token")
    if not rt:
        try:
            body = await request.json()
            rt = body.get("refresh_token")
        except Exception:
            pass
    if not rt:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token kerak")

    data = decode_token(rt)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token yaroqsiz")

    result = await db.execute(select(Admin).where(Admin.id == data["sub"]))
    admin = result.scalar_one_or_none()
    if not admin or not admin.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Foydalanuvchi topilmadi")

    payload = {"sub": str(admin.id), "role": admin.role}
    access_token = create_access_token(payload)
    new_refresh_token = create_refresh_token(payload)

    response = JSONResponse(content={
        "role": admin.role,
        "username": admin.username,
    })
    _set_auth_cookies(response, access_token, new_refresh_token)
    return response


# ─── Logout ──────────────────────────────────────────────────

@router.post("/logout")
async def logout():
    response = JSONResponse(content={"message": "Chiqish muvaffaqiyatli"})
    _clear_auth_cookies(response)
    return response


# ─── Admin yaratish ──────────────────────────────────────────

@router.post("/admins", response_model=AdminOut, status_code=201)
async def create_admin(body: AdminCreate, db: AsyncSession = Depends(get_db),
                       user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Faqat admin yangi admin yarata oladi")
    if body.role not in ("admin", "viewer"):
        raise HTTPException(status_code=400, detail="Role faqat 'admin' yoki 'viewer' bo'lishi mumkin")
    admin = Admin(
        username=body.username,
        email=body.email,
        password_hash=hash_password(body.password),
        role=body.role,
    )
    db.add(admin)
    await db.commit()
    await db.refresh(admin)
    return admin


# ─── Parol o'zgartirish ─────────────────────────────────────

@router.put("/password")
async def change_password(body: PasswordChangeRequest, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    result = await db.execute(select(Admin).where(Admin.id == user["id"]))
    admin = result.scalar_one_or_none()
    if not admin:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")
    if not verify_password(body.old_password, admin.password_hash):
        raise HTTPException(status_code=400, detail="Eski parol noto'g'ri")
    admin.password_hash = hash_password(body.new_password)
    await db.commit()
    return {"message": "Parol muvaffaqiyatli o'zgartirildi"}


# ─── Adminlar ro'yxati ──────────────────────────────────────

@router.get("/admins", response_model=list[AdminOut])
async def list_admins(db: AsyncSession = Depends(get_db),
                      user: dict = Depends(get_current_user)):
    result = await db.execute(select(Admin).order_by(Admin.created_at.desc()))
    return result.scalars().all()
