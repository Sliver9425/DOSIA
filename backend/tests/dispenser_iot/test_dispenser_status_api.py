from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.dispenser_iot.application.status import GetDispenserStatusUseCase
from app.contexts.dispenser_iot.domain.entities import (
    Dispenser,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DispenserName,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from app.contexts.dispenser_iot.interfaces.dependencies import get_dispenser_status_use_case
from tests.dispenser_iot.fakes import (
    FixedClock,
    InMemoryRegistrationRepository,
    InMemoryTelemetryRepository,
)

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
NOW = T0 + timedelta(days=2, seconds=30)


@dataclass
class Env:
    owner_id: UUID
    device_id: str
    headers: dict[str, str]
    make_token: TokenFactory

    @property
    def url(self) -> str:
        return f"/api/v1/dispensers/{self.device_id}/status"


@pytest.fixture
async def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    owner_id = uuid4()
    registration, _ = DispenserRegistration.register(
        owner_id=OwnerId(owner_id), name=DispenserName("Sala"), registered_at=T0
    )
    registrations = InMemoryRegistrationRepository()
    registrations.items[registration.id] = registration
    samples = InMemoryTelemetryRepository()
    for days, percent in ((0, 100), (1, 90), (2, 80)):  # 10 puntos por día
        await samples.add(
            TelemetryReading(
                device_id=registration.id,
                battery=BatteryLevel(percent),
                state=OperationalState.IDLE,
                recorded_at=T0 + timedelta(days=days),
            )
        )
    states = InMemoryDispenserStateStore()
    dispenser = Dispenser(id=registration.id)
    dispenser.record_heartbeat(
        TelemetryReading(
            device_id=registration.id,
            battery=BatteryLevel(80),
            state=OperationalState.IDLE,
            recorded_at=NOW - timedelta(seconds=10),
        )
    )
    await states.save(dispenser)
    use_case = GetDispenserStatusUseCase(registrations, states, samples, FixedClock(NOW))
    fastapi_app.dependency_overrides[get_dispenser_status_use_case] = lambda: use_case
    headers = {"Authorization": f"Bearer {make_token(sub=str(owner_id))}"}
    return Env(owner_id, registration.id.value, headers, make_token)


async def test_status_includes_the_battery_forecast(client: AsyncClient, env: Env) -> None:
    response = await client.get(env.url, headers=env.headers)

    assert response.status_code == 200
    body = response.json()
    assert body["device_id"] == env.device_id
    assert body["status"] == "idle"
    assert body["battery_percent"] == 80
    assert body["battery_days_remaining"] == 8.0
    assert body["last_seen_at"] is not None


async def test_another_patient_cannot_read_the_status(client: AsyncClient, env: Env) -> None:
    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    response = await client.get(env.url, headers=intruder)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "dispenser_not_found"


async def test_caregiver_role_is_rejected(client: AsyncClient, env: Env) -> None:
    token = env.make_token(role="caregiver", sub=str(env.owner_id))
    response = await client.get(
        f"{env.url}?patient_id={env.owner_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


async def test_a_linked_caregiver_reads_the_status_on_behalf_of_the_patient(
    fastapi_app: FastAPI, client: AsyncClient, env: Env
) -> None:
    from app.contexts.caregiving.domain.entities import CareLink
    from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
    from app.integrations.access import get_care_links
    from tests.caregiving.in_memory import InMemoryCareLinkRepository

    caregiver_id = uuid4()
    links = InMemoryCareLinkRepository()
    links.items.append(
        CareLink.create(
            patient_id=PatientId(env.owner_id),
            caregiver_id=CaregiverId(caregiver_id),
            patient_name=DisplayName("Abuela"),
            caregiver_name=DisplayName("María"),
            now=T0,
        )
    )
    fastapi_app.dependency_overrides[get_care_links] = lambda: links
    headers = {"Authorization": f"Bearer {env.make_token(role='caregiver', sub=str(caregiver_id))}"}

    allowed = await client.get(f"{env.url}?patient_id={env.owner_id}", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["battery_percent"] == 80

    without_patient = await client.get(env.url, headers=headers)
    assert without_patient.status_code == 422