from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.dispenser_iot.application.registrations import (
    ListDispensersUseCase,
    RegisterDispenserUseCase,
    RevokeDispenserUseCase,
    RotateCredentialUseCase,
)
from app.contexts.dispenser_iot.interfaces.dependencies import (
    DispenserUseCases,
    get_dispenser_use_cases,
)
from tests.dispenser_iot.fakes import (
    FakeGateway,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRegistrationRepository,
)

TokenFactory = Callable[..., str]


@dataclass
class Env:
    patient_id: UUID
    headers: dict[str, str]
    make_token: TokenFactory

    @property
    def collection(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/dispensers"


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    repo = InMemoryRegistrationRepository()
    uow = FakeUnitOfWork()
    gateway = FakeGateway()
    clock = FixedClock(datetime(2026, 12, 4, 13, 0, tzinfo=UTC))
    use_cases = DispenserUseCases(
        register=RegisterDispenserUseCase(repo, uow, clock),
        list_all=ListDispensersUseCase(repo),
        rotate=RotateCredentialUseCase(repo, uow, gateway),
        revoke=RevokeDispenserUseCase(repo, uow, gateway, clock),
    )
    fastapi_app.dependency_overrides[get_dispenser_use_cases] = lambda: use_cases
    patient_id = uuid4()
    headers = {"Authorization": f"Bearer {make_token(sub=str(patient_id))}"}
    return Env(patient_id, headers, make_token)


async def register(client: AsyncClient, env: Env, name: str = "Sala") -> dict[str, Any]:
    response = await client.post(env.collection, json={"name": name}, headers=env.headers)
    assert response.status_code == 201
    return response.json()


async def test_register_returns_the_credential_once_and_list_hides_it(
    client: AsyncClient, env: Env
) -> None:
    created = await register(client, env)
    assert created["device_id"].startswith("dosia-")
    assert created["credential"].startswith("dsk_")
    assert created["name"] == "Sala"

    listed = await client.get(env.collection, headers=env.headers)
    assert listed.status_code == 200
    assert [d["device_id"] for d in listed.json()] == [created["device_id"]]
    assert "credential" not in listed.json()[0]


async def test_cannot_register_for_another_patient(client: AsyncClient, env: Env) -> None:
    response = await client.post(
        f"/api/v1/patients/{uuid4()}/dispensers", json={"name": "Sala"}, headers=env.headers
    )
    assert response.status_code == 403


async def test_caregiver_role_is_rejected(client: AsyncClient, env: Env) -> None:
    token = env.make_token(role="caregiver", sub=str(env.patient_id))
    response = await client.post(
        env.collection, json={"name": "Sala"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


async def test_rotate_issues_a_new_credential_and_is_owner_only(
    client: AsyncClient, env: Env
) -> None:
    created = await register(client, env)
    url = f"/api/v1/dispensers/{created['device_id']}/credential/rotate"

    rotated = await client.post(url, headers=env.headers)
    assert rotated.status_code == 200
    assert rotated.json()["credential"] != created["credential"]

    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    denied = await client.post(url, headers=intruder)
    assert denied.status_code == 404
    assert denied.json()["error"]["code"] == "dispenser_not_found"


async def test_revoke_removes_the_dispenser(client: AsyncClient, env: Env) -> None:
    created = await register(client, env)
    url = f"/api/v1/dispensers/{created['device_id']}"

    removed = await client.delete(url, headers=env.headers)
    assert removed.status_code == 204
    assert (await client.get(env.collection, headers=env.headers)).json() == []
    assert (await client.delete(url, headers=env.headers)).status_code == 404


async def test_blank_name_is_rejected(client: AsyncClient, env: Env) -> None:
    response = await client.post(env.collection, json={"name": "   "}, headers=env.headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_device_data"