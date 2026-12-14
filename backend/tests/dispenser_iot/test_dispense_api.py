from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.dispenser_iot.application.dispensing import RequestDispenseUseCase
from app.contexts.dispenser_iot.domain.entities import (
    Dispenser,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.exceptions import (
    DoseAlreadyCompletedError,
    PlannedDoseNotFoundError,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DispenserName,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from app.contexts.dispenser_iot.interfaces.dependencies import get_request_dispense_use_case
from tests.dispenser_iot.fakes import (
    FakeDosePlan,
    FakeGateway,
    FakeUnitOfWork,
    FixedClock,
    InMemoryDispenseRequestRepository,
    InMemoryRegistrationRepository,
)

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class Env:
    owner_id: UUID
    device_id: str
    headers: dict[str, str]
    make_token: TokenFactory
    gateway: FakeGateway
    plan: FakeDosePlan
    states: InMemoryDispenserStateStore
    prescription_id: UUID
    schedule_id: UUID

    @property
    def url(self) -> str:
        return f"/api/v1/dispensers/{self.device_id}/dispense"

    def payload(self, **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "prescription_id": str(self.prescription_id),
            "schedule_id": str(self.schedule_id),
            "scheduled_for": "2026-12-04T13:00:00Z",
        }
        body.update(overrides)
        return body


@pytest.fixture
async def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    owner_id = uuid4()
    registration, _ = DispenserRegistration.register(
        owner_id=OwnerId(owner_id), name=DispenserName("Sala"), registered_at=T0
    )
    registrations = InMemoryRegistrationRepository()
    registrations.items[registration.id] = registration
    states = InMemoryDispenserStateStore()
    dispenser = Dispenser(id=registration.id)
    dispenser.record_heartbeat(
        TelemetryReading(
            device_id=registration.id,
            battery=BatteryLevel(80),
            state=OperationalState.IDLE,
            recorded_at=T0,
        )
    )
    await states.save(dispenser)
    gateway, plan = FakeGateway(), FakeDosePlan()
    use_case = RequestDispenseUseCase(
        registrations=registrations,
        requests=InMemoryDispenseRequestRepository(),
        plan=plan,
        states=states,
        gateway=gateway,
        uow=FakeUnitOfWork(),
        clock=FixedClock(T0 + timedelta(seconds=10)),
    )
    fastapi_app.dependency_overrides[get_request_dispense_use_case] = lambda: use_case
    headers = {"Authorization": f"Bearer {make_token(sub=str(owner_id))}"}
    return Env(
        owner_id, registration.id.value, headers, make_token, gateway, plan, states, uuid4(), uuid4()
    )


async def test_dispense_is_accepted_and_the_command_is_sent(client: AsyncClient, env: Env) -> None:
    response = await client.post(env.url, json=env.payload(), headers=env.headers)

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "requested"
    assert body["device_id"] == env.device_id
    assert body["pills"] == 1
    [(_, order)] = env.gateway.dispensed
    assert str(order.dose_id) == body["dose_id"]


async def test_caregiver_role_is_rejected(client: AsyncClient, env: Env) -> None:
    token = env.make_token(role="caregiver", sub=str(env.owner_id))
    response = await client.post(
        f"{env.url}?patient_id={env.owner_id}",
        json=env.payload(),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


async def test_another_patient_cannot_use_the_dispenser(client: AsyncClient, env: Env) -> None:
    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    response = await client.post(env.url, json=env.payload(), headers=intruder)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "dispenser_not_found"
    assert env.gateway.dispensed == []


async def test_an_unavailable_dispenser_returns_409(client: AsyncClient, env: Env) -> None:
    from app.contexts.dispenser_iot.domain.value_objects import DeviceId

    dispenser = await env.states.get(DeviceId(env.device_id))
    dispenser.state = OperationalState.JAMMED

    response = await client.post(env.url, json=env.payload(), headers=env.headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "dispenser_unavailable"


async def test_invalid_payloads_are_rejected(client: AsyncClient, env: Env) -> None:
    bad_compartment = await client.post(
        env.url, json=env.payload(compartment=7), headers=env.headers
    )
    naive_datetime = await client.post(
        env.url, json=env.payload(scheduled_for="2026-12-04T13:00:00"), headers=env.headers
    )
    assert bad_compartment.status_code == 422
    assert naive_datetime.status_code == 422


async def test_dose_problems_map_to_domain_errors(client: AsyncClient, env: Env) -> None:
    env.plan.error = PlannedDoseNotFoundError("x")
    missing = await client.post(env.url, json=env.payload(), headers=env.headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "planned_dose_not_found"

    env.plan.error = DoseAlreadyCompletedError("x")
    done = await client.post(env.url, json=env.payload(), headers=env.headers)
    assert done.status_code == 409
    assert done.json()["error"]["code"] == "dose_already_completed"