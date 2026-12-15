from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.assistant.application.ask_assistant import AskAssistantUseCase
from app.contexts.assistant.domain.knowledge import Severity
from app.contexts.assistant.interfaces.dependencies import get_ask_use_case
from app.core.rate_limit import FailureRateLimiter
from tests.assistant.fakes import FakeCompleter, FakeEmbedder, FakeRepository, retrieved
from tests.dispenser_iot.fakes import MutableClock

TokenFactory = Callable[..., str]
URL = "/api/v1/assistant/ask"


def install(app: FastAPI, quota: int = 30) -> None:
    limiter = FailureRateLimiter(
        MutableClock(datetime(2026, 12, 14, 12, 0, tzinfo=UTC)),
        max_failures=quota,
        window=timedelta(hours=1),
    )
    use_case = AskAssistantUseCase(
        FakeRepository([retrieved("Sildenafilo con nitratos", Severity.SEVERE)]),
        FakeEmbedder(),
        FakeCompleter(),
        limiter,
    )
    app.dependency_overrides[get_ask_use_case] = lambda: use_case


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_patients_and_caregivers_get_a_structured_answer(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    install(fastapi_app)
    body = {"question": "¿Puedo tomar ibuprofeno?", "medications": ["Warfarina 5 mg"]}
    for role in ("patient", "caregiver"):
        response = await client.post(URL, json=body, headers=bearer(make_token(role=role)))
        assert response.status_code == 200
        data = response.json()
        assert set(data) == {"answer_text", "is_danger_alert", "provider_used", "grounded", "sources"}
        assert data["provider_used"] == "groq"
        assert data["is_danger_alert"] is True
        assert data["sources"][0]["title"] == "Sildenafilo con nitratos"
        assert data["sources"][0]["severity"] == "severe"


async def test_authentication_and_payload_validation(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    install(fastapi_app)
    assert (await client.post(URL, json={"question": "¿Puedo?"})).status_code == 401
    headers = bearer(make_token())
    assert (await client.post(URL, json={"question": "ab"}, headers=headers)).status_code == 422
    too_many = {"question": "¿Puedo tomar algo?", "medications": ["x"] * 21}
    assert (await client.post(URL, json=too_many, headers=headers)).status_code == 422
    unknown = {"question": "¿Puedo tomar algo?", "dose": "5mg"}
    assert (await client.post(URL, json=unknown, headers=headers)).status_code == 422


async def test_the_hourly_quota_returns_429(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    install(fastapi_app, quota=2)
    headers = bearer(make_token(sub="5d2f9a7e-0000-4000-8000-000000000001"))
    for _ in range(2):
        assert (await client.post(URL, json={"question": "¿Puedo tomar algo?"}, headers=headers)).status_code == 200
    blocked = await client.post(URL, json={"question": "¿Puedo tomar algo?"}, headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "assistant_quota_exceeded"