from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.notifications.application.tokens import (
    RegisterPushTokenUseCase,
    UnregisterPushTokenUseCase,
)
from app.contexts.notifications.interfaces.dependencies import (
    PushTokenUseCases,
    get_push_token_use_cases,
)
from tests.notifications.fakes import InMemoryPushTokenRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

TokenFactory = Callable[..., str]
TOKEN = "ExponentPushToken[abcdefghijklmnopqrstuv]"


@dataclass
class Env:
    tokens: InMemoryPushTokenRepository
    user_id: UUID
    headers: dict[str, str]


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    tokens, uow = InMemoryPushTokenRepository(), FakeUnitOfWork()
    clock = FixedClock(datetime(2026, 12, 14, 12, 0, tzinfo=UTC))
    use_cases = PushTokenUseCases(
        register=RegisterPushTokenUseCase(tokens, uow, clock),
        unregister=UnregisterPushTokenUseCase(tokens, uow),
    )
    fastapi_app.dependency_overrides[get_push_token_use_cases] = lambda: use_cases
    user_id = uuid4()
    headers = {"Authorization": f"Bearer {make_token(role='caregiver', sub=str(user_id))}"}
    return Env(tokens, user_id, headers)


async def test_register_is_idempotent_validates_the_token_and_requires_login(
    client: AsyncClient, env: Env
) -> None:
    body = {"token": TOKEN, "platform": "android", "device_name": "Samsung de María"}
    assert (await client.put("/api/v1/push-tokens", json=body, headers=env.headers)).status_code == 204
    assert (await client.put("/api/v1/push-tokens", json=body, headers=env.headers)).status_code == 204
    assert len(await env.tokens.list_for_users([env.user_id])) == 1

    invalid = await client.put(
        "/api/v1/push-tokens", json={**body, "token": "no-es-un-token"}, headers=env.headers
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "invalid_push_token"
    wrong_platform = await client.put(
        "/api/v1/push-tokens", json={**body, "platform": "windows"}, headers=env.headers
    )
    assert wrong_platform.status_code == 422
    assert (await client.put("/api/v1/push-tokens", json=body)).status_code == 401


async def test_unregister_removes_the_token_and_can_be_repeated(client: AsyncClient, env: Env) -> None:
    await client.put(
        "/api/v1/push-tokens", json={"token": TOKEN, "platform": "ios"}, headers=env.headers
    )
    for _ in range(2):
        response = await client.delete(
            "/api/v1/push-tokens", params={"token": TOKEN}, headers=env.headers
        )
        assert response.status_code == 204
    assert await env.tokens.list_for_users([env.user_id]) == []