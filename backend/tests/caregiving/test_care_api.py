from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.caregiving.application.linking import (
    AcceptInvitationUseCase,
    CreateInvitationUseCase,
    ListCaregiversUseCase,
    ListPatientsUseCase,
    RevokeCareLinkUseCase,
)
from app.contexts.caregiving.interfaces.dependencies import (
    CaregivingUseCases,
    get_caregiving_use_cases,
)
from app.core.rate_limit import FailureRateLimiter
from tests.caregiving.in_memory import (
    FakeUnitOfWork,
    InMemoryCareLinkRepository,
    InMemoryInvitationRepository,
    MutableClock,
)

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class Env:
    patient_id: UUID
    caregiver_id: UUID
    patient: dict[str, str]
    caregiver: dict[str, str]

    @property
    def invitations_url(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/care-invitations"

    @property
    def caregivers_url(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/caregivers"


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    invitations, links = InMemoryInvitationRepository(), InMemoryCareLinkRepository()
    uow, clock = FakeUnitOfWork(), MutableClock(T0)
    limiter = FailureRateLimiter(clock, max_failures=3, window=timedelta(minutes=15))
    use_cases = CaregivingUseCases(
        create_invitation=CreateInvitationUseCase(invitations, uow, clock),
        accept_invitation=AcceptInvitationUseCase(invitations, links, uow, clock, limiter),
        list_caregivers=ListCaregiversUseCase(links),
        list_patients=ListPatientsUseCase(links),
        revoke=RevokeCareLinkUseCase(links, uow, clock),
    )
    fastapi_app.dependency_overrides[get_caregiving_use_cases] = lambda: use_cases
    patient_id, caregiver_id = uuid4(), uuid4()
    return Env(
        patient_id,
        caregiver_id,
        {"Authorization": f"Bearer {make_token(sub=str(patient_id))}"},
        {"Authorization": f"Bearer {make_token(role='caregiver', sub=str(caregiver_id))}"},
    )


async def invite(client: AsyncClient, env: Env) -> str:
    response = await client.post(
        env.invitations_url, json={"patient_name": "Abuela Rosa"}, headers=env.patient
    )
    assert response.status_code == 201
    return response.json()["code"]


async def accept(client: AsyncClient, env: Env, code: str) -> object:
    return await client.post(
        "/api/v1/care-invitations/accept",
        json={"code": code, "caregiver_name": "María"},
        headers=env.caregiver,
    )


async def test_the_invitation_flow_links_patient_and_caregiver(
    client: AsyncClient, env: Env
) -> None:
    code = await invite(client, env)
    accepted = await accept(client, env, code)
    assert accepted.status_code == 201  # type: ignore[attr-defined]
    link = accepted.json()  # type: ignore[attr-defined]
    assert link["patient_id"] == str(env.patient_id)
    assert link["caregiver_id"] == str(env.caregiver_id)

    mine = await client.get(env.caregivers_url, headers=env.patient)
    assert [c["caregiver_name"] for c in mine.json()] == ["María"]
    theirs = await client.get("/api/v1/caregivers/me/patients", headers=env.caregiver)
    assert [p["patient_name"] for p in theirs.json()] == ["Abuela Rosa"]


async def test_each_side_can_only_use_its_own_endpoints(client: AsyncClient, env: Env) -> None:
    as_caregiver = await client.post(
        env.invitations_url, json={"patient_name": "Abuela"}, headers=env.caregiver
    )
    assert as_caregiver.status_code == 403

    as_patient = await client.post(
        "/api/v1/care-invitations/accept",
        json={"code": "AAAAA-AAAAA", "caregiver_name": "María"},
        headers=env.patient,
    )
    assert as_patient.status_code == 403

    other_patients_caregivers = await client.get(
        f"/api/v1/patients/{uuid4()}/caregivers", headers=env.patient
    )
    assert other_patients_caregivers.status_code == 403


async def test_wrong_codes_are_rejected_and_then_rate_limited(
    client: AsyncClient, env: Env
) -> None:
    for _ in range(3):
        wrong = await accept(client, env, "AAAAA-AAAAA")
        assert wrong.status_code == 404  # type: ignore[attr-defined]
        assert wrong.json()["error"]["code"] == "invalid_invitation"  # type: ignore[attr-defined]

    code = await invite(client, env)
    blocked = await accept(client, env, code)  # el código es válido, pero está bloqueado
    assert blocked.status_code == 429  # type: ignore[attr-defined]
    assert blocked.json()["error"]["code"] == "too_many_attempts"  # type: ignore[attr-defined]


async def test_codes_are_case_insensitive_and_single_use(client: AsyncClient, env: Env) -> None:
    code = await invite(client, env)
    first = await accept(client, env, code.lower().replace("-", ""))
    assert first.status_code == 201  # type: ignore[attr-defined]

    other_caregiver = {"Authorization": first.request.headers["authorization"]}  # type: ignore[attr-defined]
    second = await client.post(
        "/api/v1/care-invitations/accept",
        json={"code": code, "caregiver_name": "Luis"},
        headers=other_caregiver,
    )
    assert second.status_code in {404, 409}  # ya vinculado o código consumido


async def test_patient_revokes_and_caregiver_can_leave(client: AsyncClient, env: Env) -> None:
    await accept(client, env, await invite(client, env))
    revoke_url = f"{env.caregivers_url}/{env.caregiver_id}"

    assert (await client.delete(revoke_url, headers=env.patient)).status_code == 204
    assert (await client.get(env.caregivers_url, headers=env.patient)).json() == []
    missing = await client.delete(revoke_url, headers=env.patient)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "care_link_not_found"

    await accept(client, env, await invite(client, env))  # se vuelve a vincular
    leave_url = f"/api/v1/caregivers/me/patients/{env.patient_id}"
    assert (await client.delete(leave_url, headers=env.caregiver)).status_code == 204
    assert (await client.get("/api/v1/caregivers/me/patients", headers=env.caregiver)).json() == []