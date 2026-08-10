"""
Tests for app.core.security — password hashing, JWT creation / decoding,
and the get_current_user dependency.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from jose import jwt

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
)
from app.config import settings


# ── Password hashing ────────────────────────────────────────────

class TestPasswordHashing:
    def test_hash_returns_bcrypt_string(self):
        hashed = hash_password("my-secret")
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

    def test_hash_is_not_plaintext(self):
        assert hash_password("password") != "password"

    def test_verify_correct_password(self):
        hashed = hash_password("correct")
        assert verify_password("correct", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # different salts

    def test_verify_empty_password(self):
        hashed = hash_password("")
        assert verify_password("", hashed) is True
        assert verify_password("notempty", hashed) is False


# ── Access token ─────────────────────────────────────────────────

class TestAccessToken:
    def test_create_and_decode(self):
        data = {"sub": str(uuid.uuid4()), "role": "admin"}
        token = create_access_token(data)
        decoded = decode_token(token)
        assert decoded["sub"] == data["sub"]
        assert decoded["role"] == "admin"
        assert decoded["type"] == "access"

    def test_token_contains_expiry(self):
        token = create_access_token({"sub": "u1"})
        decoded = decode_token(token)
        assert "exp" in decoded

    def test_expired_token_returns_empty(self):
        expire = datetime.utcnow() - timedelta(seconds=10)
        token = jwt.encode(
            {"sub": "u1", "exp": expire, "type": "access"},
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )
        assert decode_token(token) == {}

    def test_tampered_token_returns_empty(self):
        token = create_access_token({"sub": "u1"})
        tampered = token[:-4] + "XXXX"
        assert decode_token(tampered) == {}

    def test_completely_invalid_string(self):
        assert decode_token("not-a-jwt") == {}


# ── Refresh token ────────────────────────────────────────────────

class TestRefreshToken:
    def test_create_and_decode(self):
        data = {"sub": str(uuid.uuid4()), "role": "superadmin"}
        token = create_refresh_token(data)
        decoded = decode_token(token)
        assert decoded["sub"] == data["sub"]
        assert decoded["type"] == "refresh"

    def test_refresh_has_longer_expiry_than_access(self):
        data = {"sub": "u1"}
        access = decode_token(create_access_token(data))
        refresh = decode_token(create_refresh_token(data))
        assert refresh["exp"] > access["exp"]


# ── get_current_user ─────────────────────────────────────────────

class TestGetCurrentUser:
    def test_valid_bearer_token(self):
        uid = str(uuid.uuid4())
        token = create_access_token({"sub": uid, "role": "admin"})
        user = get_current_user(f"Bearer {token}")
        assert user["id"] == uid
        assert user["role"] == "admin"

    def test_missing_bearer_prefix(self):
        token = create_access_token({"sub": "u1"})
        # FastAPI DI access_token=None uzatadi — to'g'ridan-to'g'ri chaqiruvda
        # ham shuni beramiz (aks holda Cookie marker obyekti tushardi)
        with pytest.raises(Exception) as exc_info:
            get_current_user(token, None)
        assert exc_info.value.status_code == 401

    def test_invalid_token(self):
        with pytest.raises(Exception) as exc_info:
            get_current_user("Bearer bad.token.value")
        assert exc_info.value.status_code == 401

    def test_expired_bearer_token(self):
        expire = datetime.utcnow() - timedelta(seconds=10)
        token = jwt.encode(
            {"sub": "u1", "exp": expire, "type": "access"},
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )
        with pytest.raises(Exception) as exc_info:
            get_current_user(f"Bearer {token}")
        assert exc_info.value.status_code == 401

    def test_role_defaults_to_viewer(self):
        # Role da'vosisiz token eng kam huquqli (viewer) bo'ladi — admin EMAS
        token = create_access_token({"sub": "u1"})
        user = get_current_user(f"Bearer {token}")
        assert user["role"] == "viewer"
