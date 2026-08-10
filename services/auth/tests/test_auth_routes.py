"""
Tests for auth API routes (app.api.auth).

Joriy API: login/refresh httpOnly cookie o'rnatadi va {role, username}
qaytaradi (token BODY'da emas). org_id/superadmin tushunchalari yo'q
(single-org flat schema). Rate limiter conftest'da mock qilingan.
"""

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token, create_refresh_token
from app.models.admin import Admin


# ── POST /auth/login ─────────────────────────────────────────────

class TestLogin:
    async def test_login_success(self, client: AsyncClient, admin_user: Admin):
        resp = await client.post(
            "/auth/login",
            json={"username": admin_user.username, "password": "Secret123!"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["role"] == admin_user.role
        assert body["username"] == admin_user.username
        # Tokenlar BODY'da emas, httpOnly cookie'da
        assert "access_token" not in body
        set_cookie = resp.headers.get("set-cookie", "")
        assert "access_token" in set_cookie and "refresh_token" in set_cookie

    async def test_login_wrong_password(self, client: AsyncClient, admin_user: Admin):
        resp = await client.post(
            "/auth/login",
            json={"username": admin_user.username, "password": "WrongPass!"},
        )
        assert resp.status_code == 401

    async def test_login_wrong_username(self, client: AsyncClient, admin_user: Admin):
        resp = await client.post(
            "/auth/login",
            json={"username": "nonexistent", "password": "Secret123!"},
        )
        assert resp.status_code == 401

    async def test_login_inactive_user(self, client: AsyncClient, inactive_user: Admin):
        resp = await client.post(
            "/auth/login",
            json={"username": inactive_user.username, "password": "Secret123!"},
        )
        assert resp.status_code == 401

    async def test_login_empty_body(self, client: AsyncClient):
        resp = await client.post("/auth/login", json={})
        assert resp.status_code == 422  # validation error


# ── POST /auth/refresh ──────────────────────────────────────────

class TestRefresh:
    async def test_refresh_success(self, client: AsyncClient, admin_user: Admin):
        refresh_tok = create_refresh_token({"sub": str(admin_user.id), "role": admin_user.role})
        resp = await client.post("/auth/refresh", json={"refresh_token": refresh_tok})
        assert resp.status_code == 200
        body = resp.json()
        assert body["username"] == admin_user.username
        set_cookie = resp.headers.get("set-cookie", "")
        assert "access_token" in set_cookie

    async def test_refresh_with_access_token_rejected(self, client: AsyncClient, admin_user: Admin):
        """access token (type=access) refresh sifatida qabul qilinmaydi."""
        access_tok = create_access_token({"sub": str(admin_user.id), "role": admin_user.role})
        resp = await client.post("/auth/refresh", json={"refresh_token": access_tok})
        assert resp.status_code == 401

    async def test_refresh_invalid_token(self, client: AsyncClient):
        resp = await client.post("/auth/refresh", json={"refresh_token": "invalid.jwt.token"})
        assert resp.status_code == 401

    async def test_refresh_missing_token(self, client: AsyncClient):
        resp = await client.post("/auth/refresh", json={})
        assert resp.status_code == 401

    async def test_refresh_inactive_user(self, client: AsyncClient, inactive_user: Admin):
        refresh_tok = create_refresh_token({"sub": str(inactive_user.id), "role": inactive_user.role})
        resp = await client.post("/auth/refresh", json={"refresh_token": refresh_tok})
        assert resp.status_code == 401


# ── POST /auth/logout ───────────────────────────────────────────

class TestLogout:
    async def test_logout_clears_cookies(self, client: AsyncClient):
        resp = await client.post("/auth/logout")
        assert resp.status_code == 200
        # delete_cookie Max-Age=0 / expires bilan set-cookie yuboradi
        assert "access_token" in resp.headers.get("set-cookie", "")


# ── POST /auth/admins ───────────────────────────────────────────

class TestCreateAdmin:
    async def test_create_admin_as_admin(self, client: AsyncClient, auth_header: dict):
        resp = await client.post(
            "/auth/admins",
            json={"username": "newadmin", "email": "newadmin@example.com",
                  "password": "Str0ngP@ss", "role": "admin"},
            headers=auth_header,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["username"] == "newadmin"
        assert body["role"] == "admin"
        assert body["is_active"] is True

    async def test_create_admin_forbidden_for_viewer(self, client: AsyncClient, viewer_header: dict):
        resp = await client.post(
            "/auth/admins",
            json={"username": "another", "email": "another@example.com",
                  "password": "Pass1234!", "role": "admin"},
            headers=viewer_header,
        )
        assert resp.status_code == 403

    async def test_create_admin_invalid_role(self, client: AsyncClient, auth_header: dict):
        resp = await client.post(
            "/auth/admins",
            json={"username": "weird", "email": "weird@example.com",
                  "password": "Pass1234!", "role": "superadmin"},
            headers=auth_header,
        )
        assert resp.status_code == 400

    async def test_create_admin_no_auth(self, client: AsyncClient):
        resp = await client.post(
            "/auth/admins",
            json={"username": "noauth", "email": "noauth@example.com", "password": "Pass1234!"},
        )
        assert resp.status_code == 401  # token yo'q


# ── GET /auth/admins ────────────────────────────────────────────

class TestListAdmins:
    async def test_list_admins_authenticated(self, client: AsyncClient, admin_user: Admin, auth_header: dict):
        resp = await client.get("/auth/admins", headers=auth_header)
        assert resp.status_code == 200
        admins = resp.json()
        assert isinstance(admins, list)
        assert admin_user.username in [a["username"] for a in admins]

    async def test_list_admins_unauthenticated(self, client: AsyncClient):
        resp = await client.get("/auth/admins")
        assert resp.status_code == 401

    async def test_list_admins_invalid_token(self, client: AsyncClient):
        resp = await client.get("/auth/admins", headers={"Authorization": "Bearer invalid.token.here"})
        assert resp.status_code == 401


# ── GET /health ──────────────────────────────────────────────────

class TestHealth:
    async def test_health_endpoint(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "service": "auth"}


# ── PUT /auth/password ──────────────────────────────────────────

class TestChangePassword:
    async def test_change_password_success(self, client: AsyncClient, admin_user: Admin, auth_header: dict):
        resp = await client.put(
            "/auth/password",
            json={"old_password": "Secret123!", "new_password": "N3wP@ssword"},
            headers=auth_header,
        )
        assert resp.status_code == 200

    async def test_change_password_wrong_old(self, client: AsyncClient, admin_user: Admin, auth_header: dict):
        resp = await client.put(
            "/auth/password",
            json={"old_password": "WRONG", "new_password": "N3wP@ssword"},
            headers=auth_header,
        )
        assert resp.status_code == 400

    async def test_change_password_no_auth(self, client: AsyncClient):
        resp = await client.put(
            "/auth/password",
            json={"old_password": "a", "new_password": "b"},
        )
        assert resp.status_code == 401
