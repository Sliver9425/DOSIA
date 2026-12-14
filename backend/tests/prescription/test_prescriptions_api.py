from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.prescription.application.prescriptions import (
    AddScheduleUseCase,
    CreatePrescriptionUseCase,
    DeactivatePrescriptionUseCase,
    GetPrescriptionUseCase,
    ListPrescriptionsUseCase,
    RemoveScheduleUseCase,
    UpdatePrescriptionUseCase,
)
from app.contexts.prescription.interfaces.dependencies import (
    PrescriptionUseCases,
    get_prescription_use_cases,
)
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryPrescriptionRepository,
)

TokenFactory = Callable[..., str]
EVERY_DAY_LIST = [0, 1, 2, 3, 4, 5, 6]


@dataclass
class Env:
    patient_id: UUID
    headers: dict[str, str]
    make_token: TokenFactory

    @property
    def collection(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/prescriptions"


def create_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "medication_name": "Losartán 50 mg",
        "pills": 1,
        "timezone": "America/Guayaquil",
        "start_date": "2026-12-01",
        "schedules": [{"dose_time": "08:00", "days": EVERY_DAY_LIST}],
    }
    body.update(overrides)
    return body


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    repo = InMemoryPrescriptionRepository([])
    uow = FakeUnitOfWork()
    clock = FixedClock(datetime(2026, 12, 5, 3, 0, tzinfo=UTC))
    use_cases = PrescriptionUseCases(
        create=CreatePrescriptionUseCase(repo, uow, clock),
        list_all=ListPrescriptionsUseCase(repo),
        get=GetPrescriptionUseCase(repo),
        update=UpdatePrescriptionUseCase(repo, uow),
        deactivate=DeactivatePrescriptionUseCase(repo, uow),
        add_schedule=AddScheduleUseCase(repo, uow, clock),
        remove_schedule=RemoveScheduleUseCase(repo, uow),
    )
    fastapi_app.dependency_overrides[get_prescription_use_cases] = lambda: use_cases
    patient_id = uuid4()
    headers = {"Authorization": f"Bearer {make_token(sub=str(patient_id))}"}
    return Env(patient_id, headers, make_token)


async def create_prescription(client: AsyncClient, env: Env, **overrides: Any) -> dict[str, Any]:
    response = await client.post(
        env.collection, json=create_body(**overrides), headers=env.headers
    )
    assert response.status_code == 201
    return response.json()


async def test_creates_a_prescription(client: AsyncClient, env: Env) -> None:
    response = await client.post(env.collection, json=create_body(), headers=env.headers)
    assert response.status_code == 201
    body = response.json()
    assert body["patient_id"] == str(env.patient_id)
    assert body["medication_name"] == "Losartán 50 mg"
    assert body["active"] is True
    assert body["timezone"] == "America/Guayaquil"
    assert body["schedules"][0]["dose_time"] == "08:00:00"
    assert body["schedules"][0]["days"] == EVERY_DAY_LIST


async def test_cannot_create_for_another_patient(client: AsyncClient, env: Env) -> None:
    response = await client.post(
        f"/api/v1/patients/{uuid4()}/prescriptions", json=create_body(), headers=env.headers
    )
    assert response.status_code == 403


async def test_create_requires_at_least_one_schedule(client: AsyncClient, env: Env) -> None:
    response = await client.post(
        env.collection, json=create_body(schedules=[]), headers=env.headers
    )
    assert response.status_code == 422


async def test_list_excludes_deactivated_unless_requested(client: AsyncClient, env: Env) -> None:
    first = await create_prescription(client, env)
    await create_prescription(client, env, medication_name="Metformina 850 mg")
    deactivated = await client.post(
        f"/api/v1/prescriptions/{first['id']}/deactivate", headers=env.headers
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False

    active = await client.get(env.collection, headers=env.headers)
    everything = await client.get(f"{env.collection}?active_only=false", headers=env.headers)
    assert [p["medication_name"] for p in active.json()] == ["Metformina 850 mg"]
    assert len(everything.json()) == 2


async def test_another_patient_cannot_see_the_prescription(
    client: AsyncClient, env: Env
) -> None:
    created = await create_prescription(client, env)
    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    response = await client.get(f"/api/v1/prescriptions/{created['id']}", headers=intruder)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "prescription_not_found"


async def test_patch_updates_clears_and_rejects_immutable_fields(
    client: AsyncClient, env: Env
) -> None:
    created = await create_prescription(client, env, end_date="2026-12-31")
    url = f"/api/v1/prescriptions/{created['id']}"

    patched = await client.patch(url, json={"pills": 2, "end_date": None}, headers=env.headers)
    assert patched.status_code == 200
    assert patched.json()["pills"] == 2
    assert patched.json()["end_date"] is None
    assert patched.json()["medication_name"] == "Losartán 50 mg"

    immutable = await client.patch(url, json={"timezone": "America/Lima"}, headers=env.headers)
    assert immutable.status_code == 422


async def test_add_schedule_and_conflict(client: AsyncClient, env: Env) -> None:
    created = await create_prescription(client, env)
    url = f"/api/v1/prescriptions/{created['id']}/schedules"

    added = await client.post(url, json={"dose_time": "20:00"}, headers=env.headers)
    assert added.status_code == 201
    assert len(added.json()["schedules"]) == 2

    conflict = await client.post(
        url, json={"dose_time": "08:00", "days": [0]}, headers=env.headers
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "schedule_conflict"


async def test_remove_schedule_but_never_the_last_one(client: AsyncClient, env: Env) -> None:
    created = await create_prescription(
        client,
        env,
        schedules=[
            {"dose_time": "08:00", "days": EVERY_DAY_LIST},
            {"dose_time": "20:00", "days": EVERY_DAY_LIST},
        ],
    )
    first, second = (s["id"] for s in created["schedules"])
    base = f"/api/v1/prescriptions/{created['id']}/schedules"

    removed = await client.delete(f"{base}/{first}", headers=env.headers)
    assert removed.status_code == 200
    assert [s["id"] for s in removed.json()["schedules"]] == [second]

    last = await client.delete(f"{base}/{second}", headers=env.headers)
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "business_rule_violation"


async def test_caregiver_role_is_rejected(client: AsyncClient, env: Env) -> None:
    headers = {
        "Authorization": f"Bearer {env.make_token(role='caregiver', sub=str(env.patient_id))}"
    }
    response = await client.post(env.collection, json=create_body(), headers=headers)
    assert response.status_code == 403