from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.alerts.application.alerts import AcknowledgeAlertUseCase, ListAlertsUseCase
from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.interfaces.dependencies import AlertsUseCases, get_alerts_use_cases
from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.integrations.access import get_care_links
from tests.alerts.in_memory import InMemoryAlertRepository
from tests.caregiving.in_memory import InMemoryCareLinkRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class Env:
    patient_id: UUID
    repo: InMemoryAlertRepository
    older: Alert
    newer: Alert
    foreign: Alert
    make_token: TokenFactory

    def headers(self, **kwargs: object) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.make_token(**kwargs)}"}


@pytest.fixture
async def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    patient_id = uuid4()
    repo = InMemoryAlertRepository()
    older, newer = (
        Alert.create(
            patient_id=patient_id,
            kind=AlertKind.DOSE_MISSED,
            data={"medication": "Losartán 50 mg"},
            now=T0 + timedelta(hours=hours),
        )
        for hours in (0, 1)
    )
    foreign = Alert.create(
        patient_id=uuid4(), kind=AlertKind.DOSE_MISSED, data={}, now=T0 + timedelta(hours=2)
    )
    for alert in (older, newer, foreign):
        await repo.add(alert)
    use_cases = AlertsUseCases(
        list_alerts=ListAlertsUseCase(repo),
        acknowledge=AcknowledgeAlertUseCase(repo, FakeUnitOfWork(), FixedClock(T0 + timedelta(days=1))),
    )
    fastapi_app.dependency_overrides[get_alerts_use_cases] = lambda: use_cases
    return Env(patient_id, repo, older, newer, foreign, make_token)


async def test_patient_lists_and_acknowledges_alerts(client: AsyncClient, env: Env) -> None:
    headers = env.headers(sub=str(env.patient_id))
    url = f"/api/v1/patients/{env.patient_id}/alerts"

    listed = await client.get(url, headers=headers)
    assert [a["id"] for a in listed.json()] == [str(env.newer.id), str(env.older.id)]

    acked = await client.post(f"/api/v1/alerts/{env.newer.id}/acknowledge", headers=headers)
    assert acked.status_code == 200
    assert acked.json()["acknowledged_by"] == str(env.patient_id)

    pending = await client.get(url, headers=headers)
    assert [a["id"] for a in pending.json()] == [str(env.older.id)]
    everything = await client.get(f"{url}?unacknowledged_only=false", headers=headers)
    assert len(everything.json()) == 2

    foreign = await client.post(f"/api/v1/alerts/{env.foreign.id}/acknowledge", headers=headers)
    assert foreign.status_code == 404
    assert foreign.json()["error"]["code"] == "alert_not_found"


async def test_a_linked_caregiver_sees_and_acknowledges_alerts(
    fastapi_app: FastAPI, client: AsyncClient, env: Env
) -> None:
    caregiver_id = uuid4()
    links = InMemoryCareLinkRepository()
    links.items.append(
        CareLink.create(
            patient_id=PatientId(env.patient_id),
            caregiver_id=CaregiverId(caregiver_id),
            patient_name=DisplayName("Abuela"),
            caregiver_name=DisplayName("María"),
            now=T0,
        )
    )
    fastapi_app.dependency_overrides[get_care_links] = lambda: links
    headers = env.headers(role="caregiver", sub=str(caregiver_id))

    listed = await client.get(f"/api/v1/patients/{env.patient_id}/alerts", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    acked = await client.post(
        f"/api/v1/alerts/{env.older.id}/acknowledge?patient_id={env.patient_id}", headers=headers
    )
    assert acked.status_code == 200
    assert acked.json()["acknowledged_by"] == str(caregiver_id)

    stranger = env.headers(role="caregiver", sub=str(uuid4()))
    denied = await client.get(f"/api/v1/patients/{env.patient_id}/alerts", headers=stranger)
    assert denied.status_code == 403