from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.prescription.application.register_dose import RegisterDoseUseCase
from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    parse_timezone,
)
from app.contexts.prescription.interfaces.dependencies import get_register_dose_use_case
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

TokenFactory = Callable[..., str]
SCHEDULED_FOR = "2026-12-04T13:00:00Z"
RECORDED_AT = "2026-12-04T13:05:00Z"


@dataclass
class Env:
    prescription: Prescription
    schedule: Schedule
    token: str

    @property
    def url(self) -> str:
        return f"/api/v1/prescriptions/{self.prescription.id}/dose-logs"

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def payload(self, **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "client_event_id": str(uuid4()),
            "schedule_id": str(self.schedule.id),
            "status": "taken",
            "scheduled_for": SCHEDULED_FOR,
            "recorded_at": RECORDED_AT,
        }
        body.update(overrides)
        return body


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    patient_id = uuid4()
    schedule = Schedule.new(time(8, 0))
    prescription = Prescription.create(
        patient_id=PatientId(patient_id),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[schedule],
    )
    use_case = RegisterDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        InMemoryDoseLogRepository(),
        FakeUnitOfWork(),
        FixedClock(datetime(2026, 12, 4, 13, 10, tzinfo=UTC)),
    )
    fastapi_app.dependency_overrides[get_register_dose_use_case] = lambda: use_case
    return Env(prescription, schedule, make_token(sub=str(patient_id)))


async def test_requires_authentication(client: AsyncClient, env: Env) -> None:
    response = await client.post(env.url, json=env.payload())
    assert response.status_code == 401


async def test_caregiver_cannot_register_doses(
    client: AsyncClient, env: Env, make_token: TokenFactory
) -> None:
    headers = {"Authorization": f"Bearer {make_token(role='caregiver')}"}
    # Un cuidador debe indicar el paciente; sin vínculo con él, recibe 403
    response = await client.post(
        f"{env.url}?patient_id={uuid4()}", json=env.payload(), headers=headers
    )
    assert response.status_code == 403


async def test_creates_then_replays_idempotently(client: AsyncClient, env: Env) -> None:
    body = env.payload()
    first = await client.post(env.url, json=body, headers=env.headers)
    second = await client.post(env.url, json=body, headers=env.headers)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["status"] == "taken"


async def test_same_event_with_different_payload_returns_409(
    client: AsyncClient, env: Env
) -> None:
    body = env.payload()
    await client.post(env.url, json=body, headers=env.headers)
    response = await client.post(
        env.url, json={**body, "status": "skipped"}, headers=env.headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "idempotency_conflict"


async def test_unknown_prescription_returns_404(client: AsyncClient, env: Env) -> None:
    url = f"/api/v1/prescriptions/{uuid4()}/dose-logs"
    response = await client.post(url, json=env.payload(), headers=env.headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "prescription_not_found"


async def test_invalid_occurrence_returns_422_with_code(client: AsyncClient, env: Env) -> None:
    body = env.payload(scheduled_for="2026-12-04T13:01:00Z")
    response = await client.post(env.url, json=body, headers=env.headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_occurrence"


async def test_naive_datetime_is_rejected(client: AsyncClient, env: Env) -> None:
    body = env.payload(recorded_at="2026-12-04T13:05:00")
    response = await client.post(env.url, json=body, headers=env.headers)
    assert response.status_code == 422


async def test_missed_status_cannot_be_sent_by_clients(client: AsyncClient, env: Env) -> None:
    response = await client.post(
        env.url, json=env.payload(status="missed"), headers=env.headers
    )
    assert response.status_code == 422