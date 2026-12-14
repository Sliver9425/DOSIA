import os
import time
import uuid
from collections.abc import AsyncIterator, Callable

import jwt
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

# Deben fijarse antes de importar la app: los tests no usan BD ni Supabase reales
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/test")
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_JWT_SECRET"] = "test-secret-test-secret-test-secret-1234"
os.environ["SUPABASE_JWT_AUDIENCE"] = "authenticated"
os.environ["CORS_ORIGINS"] = '["http://localhost:5173","http://localhost:8081"]'
os.environ["BACKGROUND_TASKS_ENABLED"] = "false"
os.environ["MISSED_CHECK_INTERVAL_SECONDS"] = "3600"

TEST_SECRET = os.environ["SUPABASE_JWT_SECRET"]


@pytest.fixture
def fastapi_app() -> FastAPI:
    from app.integrations.access import get_care_links
    from app.main import create_app
    from tests.caregiving.in_memory import InMemoryCareLinkRepository

    app = create_app()
    # Por defecto nadie tiene vínculos: un cuidador sin vínculo recibe 403 sin tocar la BD
    app.dependency_overrides[get_care_links] = lambda: InMemoryCareLinkRepository()
    return app


@pytest.fixture
async def client(fastapi_app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def make_token() -> Callable[..., str]:
    def _make(
        *,
        role: str = "patient",
        with_role: bool = True,
        aud: str = "authenticated",
        exp_delta: int = 3600,
        secret: str = TEST_SECRET,
        alg: str = "HS256",
        sub: str | None = None,
    ) -> str:
        now = int(time.time())
        claims = {
            "sub": sub or str(uuid.uuid4()),
            "email": "paciente@test.com",
            "aud": aud,
            "iss": "https://test.supabase.co/auth/v1",
            "iat": now,
            "exp": now + exp_delta,
            "role": "authenticated",
            "app_metadata": {"role": role} if with_role else {},
        }
        return jwt.encode(claims, secret, algorithm=alg)

    return _make


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Sesión sobre una transacción externa que siempre se revierte (no deja datos)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Define TEST_DATABASE_URL para ejecutar los tests de base de datos")
    engine = create_async_engine(
        url, poolclass=NullPool, connect_args={"statement_cache_size": 0}
    )
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()