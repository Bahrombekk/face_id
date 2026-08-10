"""
Shared fixtures for auth service tests.

Uses an in-memory SQLite database via aiosqlite so tests run without
a real PostgreSQL instance.  The Admin model's UUID column is adapted
to work with SQLite by rendering as CHAR(32).
"""

import os
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, String
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

# ---------------------------------------------------------------------------
# Environment variables MUST be set before any app module is imported,
# because `app.config.Settings` reads them at import time.
# ---------------------------------------------------------------------------
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-that-is-long-enough-32chars!")

from app.db.database import Base, get_db  # noqa: E402
from app.models.admin import Admin  # noqa: E402  (registers the model)
from app.core.security import hash_password, create_access_token  # noqa: E402

# ---------------------------------------------------------------------------
# SQLite does not support the PostgreSQL UUID type.  We register a type
# adapter so that UUID columns are stored as CHAR(32) in SQLite.
# ---------------------------------------------------------------------------
import sqlalchemy as _sa  # noqa: E402
from sqlalchemy.dialects.postgresql import UUID as PG_UUID  # noqa: E402


class _SqliteGUID(_sa.types.TypeDecorator):
    """SQLite uchun UUID<->str: bind'da har qanday qiymatni str qiladi
    (model default'i uuid.UUID obyekti qaytarsa ham sqlite bind qila oladi)."""
    impl = _sa.String(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else None

    def process_result_value(self, value, dialect):
        return value


# Test jarayonida (faqat shu process) UUID ustunlarni GUID'ga almashtiramiz —
# prod modeli o'zgarmaydi.
for _col in Admin.__table__.columns:
    if isinstance(_col.type, PG_UUID):
        _col.type = _SqliteGUID()


# ---------------------------------------------------------------------------
# Async engine & session factory that point at an in-memory SQLite DB.
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestAsyncSession = async_sessionmaker(test_engine, expire_on_commit=False)


async def _override_get_db():
    async with TestAsyncSession() as session:
        yield session


# ---------------------------------------------------------------------------
# Mock the Redis-based rate limiter so it never blocks.
# ---------------------------------------------------------------------------
_noop_rate_limit = AsyncMock(return_value=None)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def _dispose_test_engine():
    """Sessiya oxirida engine'ni dispose qilamiz: aiosqlite har bir ulanish uchun
    non-daemon thread ochadi — pool yopilmasa pytest tugagach ham process osilib
    qoladi (CI'da "40 passed"dan keyin step hech qachon tugamaydi)."""
    yield
    import asyncio
    asyncio.run(test_engine.dispose())


@pytest.fixture(autouse=True)
def _mock_rate_limit():
    """Patch the rate-limiter for every test so Redis is never contacted."""
    with patch("app.api.auth.check_login_rate_limit", _noop_rate_limit):
        yield


@pytest.fixture(autouse=True)
async def _setup_database():
    """Create all tables before each test and drop them after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db_session():
    """Provide a raw async session for test helpers."""
    async with TestAsyncSession() as session:
        yield session


@pytest.fixture
async def client():
    """httpx.AsyncClient wired to the FastAPI app with DB override."""
    from app.main import app

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helper: seed an admin row directly into the test DB.
# ---------------------------------------------------------------------------

async def _create_admin(
    *,
    username: str = "testadmin",
    email: str = "test@example.com",
    password: str = "Secret123!",
    role: str = "admin",
    is_active: bool = True,
) -> Admin:
    async with TestAsyncSession() as session:
        admin = Admin(
            id=uuid.uuid4(),
            username=username,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
            created_at=datetime.utcnow(),
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        return admin


@pytest.fixture
async def admin_user() -> Admin:
    """Huquqli admin (role=admin) — admin yaratishi mumkin."""
    return await _create_admin(username="adminuser", email="admin@example.com", role="admin")


@pytest.fixture
async def viewer_user() -> Admin:
    """Kam huquqli foydalanuvchi (role=viewer) — admin yarata olmaydi."""
    return await _create_admin(username="vieweruser", email="viewer@example.com", role="viewer")


@pytest.fixture
async def inactive_user() -> Admin:
    """Nofaol admin."""
    return await _create_admin(
        username="inactive", email="inactive@example.com", is_active=False,
    )


# ---------------------------------------------------------------------------
# Token fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_token(admin_user: Admin) -> str:
    return create_access_token({"sub": str(admin_user.id), "role": admin_user.role})


@pytest.fixture
def viewer_token(viewer_user: Admin) -> str:
    return create_access_token({"sub": str(viewer_user.id), "role": viewer_user.role})


@pytest.fixture
def auth_header(admin_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def viewer_header(viewer_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {viewer_token}"}
