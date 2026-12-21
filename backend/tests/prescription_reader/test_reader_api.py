from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.prescription_reader.application.read_prescription import (
    ReadPrescriptionPhotoUseCase,
)
from app.contexts.prescription_reader.domain.exceptions import DraftUnavailableError
from app.contexts.prescription_reader.domain.models import PhotoImage
from app.contexts.prescription_reader.interfaces.dependencies import get_reader_use_case
from app.core.rate_limit import FailureRateLimiter
from tests.dispenser_iot.fakes import MutableClock
from tests.prescription_reader.fakes import DEFAULT_IMAGE, FakeImageSource, FakeVision

TokenFactory = Callable[..., str]
URL = "/api/v1/photos/{photo_id}/prescription-draft"
T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def install(
    app: FastAPI,
    *,
    image: PhotoImage | None = DEFAULT_IMAGE,
    vision: FakeVision | None = None,
    quota: int = 10,
) -> None:
    limiter = FailureRateLimiter(MutableClock(T0), max_failures=quota, window=timedelta(hours=1))
    use_case = ReadPrescriptionPhotoUseCase(FakeImageSource(image), vision or FakeVision(), limiter)
    app.dependency_overrides[get_reader_use_case] = lambda: use_case


async def test_a_consenting_patient_gets_a_draft_that_is_clearly_marked(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    install(fastapi_app)
    url = URL.format(photo_id=uuid4())
    headers = {"Authorization": f"Bearer {make_token(sub=str(uuid4()))}"}

    response = await client.post(url, json={"consent": True}, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["is_draft"] is True
    assert body["provider_used"] == "ollama"
    assert "revisa" in body["notice"].lower()
    [medication] = body["medications"]
    assert medication["name"] == "Losartán"
    assert medication["strength"] == "50 mg"
    assert medication["times"] == ["08:00:00", "20:00:00"]
    assert medication["days"] == [0, 1, 2, 3, 4, 5, 6]
    assert medication["confidence"] == "medium"
    assert medication["notes"]

    assert (await client.post(url, json={"consent": True})).status_code == 401
    assert (await client.post(url, json={}, headers=headers)).status_code == 422


async def test_errors_are_mapped_to_clear_codes_and_the_quota_returns_429(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    headers = {"Authorization": f"Bearer {make_token(sub=str(uuid4()))}"}
    url = URL.format(photo_id=uuid4())
    cases = (
        ({}, {"consent": False}, 422, "consent_required"),
        ({"image": None}, {"consent": True}, 404, "photo_not_found"),
        ({"vision": FakeVision(text="no sé")}, {"consent": True}, 422, "unreadable_photo"),
        (
            {"vision": FakeVision(error=DraftUnavailableError("down"))},
            {"consent": True},
            503,
            "draft_unavailable",
        ),
    )
    for options, body, status, code in cases:
        install(fastapi_app, **options)
        response = await client.post(url, json=body, headers=headers)
        assert response.status_code == status
        assert response.json()["error"]["code"] == code

    install(fastapi_app, quota=1)
    assert (await client.post(url, json={"consent": True}, headers=headers)).status_code == 200
    blocked = await client.post(url, json={"consent": True}, headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "draft_quota_exceeded"