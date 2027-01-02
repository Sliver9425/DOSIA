from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.contexts.promotions.application.find_promotions import FindPromotionsUseCase
from app.contexts.promotions.domain.models import ActiveMedication
from app.contexts.promotions.interfaces.dependencies import get_find_promotions_use_case
from app.integrations.access import get_care_links
from tests.caregiving.in_memory import InMemoryCareLinkRepository
from tests.prescription.in_memory import FixedClock
from tests.promotions.fakes import FakeCatalog, FakeMedications, promo

TokenFactory = Callable[..., str]
NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


@dataclass
class Env:
    patient_id: UUID
    headers: dict[str, str]
    make_token: TokenFactory

    @property
    def url(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/promotions"


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    catalog = FakeCatalog(
        [promo(id="demo-1", discount_percent=15, valid_until=date(2027, 12, 31))]
    )
    medications = FakeMedications([ActiveMedication("Losartán 50 mg", "La de la presión")])
    use_case = FindPromotionsUseCase(catalog, medications, FixedClock(NOW))
    fastapi_app.dependency_overrides[get_find_promotions_use_case] = lambda: use_case
    patient_id = uuid4()
    return Env(patient_id, {"Authorization": f"Bearer {make_token(sub=str(patient_id))}"}, make_token)


async def test_a_patient_sees_clearly_labelled_advertisements(client: AsyncClient, env: Env) -> None:
    response = await client.get(env.url, headers=env.headers)

    assert response.status_code == 200
    [item] = response.json()
    assert item["id"] == "demo-1"
    assert item["discount_percent"] == 15
    assert item["matched_medications"] == ["La de la presión"]
    assert item["is_advertisement"] is True
    assert item["is_demo"] is True
    assert "no comparte tus datos" in item["disclosure"]
    assert (await client.get(env.url)).status_code == 401


async def test_only_the_patient_and_linked_caregivers_can_read_them(
    fastapi_app: FastAPI, client: AsyncClient, env: Env
) -> None:
    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    assert (await client.get(env.url, headers=intruder)).status_code == 403

    caregiver_id = uuid4()
    caregiver = {"Authorization": f"Bearer {env.make_token(role='caregiver', sub=str(caregiver_id))}"}
    assert (await client.get(env.url, headers=caregiver)).status_code == 403  # sin vínculo

    links = InMemoryCareLinkRepository()
    links.items.append(
        CareLink.create(
            patient_id=PatientId(env.patient_id),
            caregiver_id=CaregiverId(caregiver_id),
            patient_name=DisplayName("Abuela"),
            caregiver_name=DisplayName("María"),
            now=NOW,
        )
    )
    fastapi_app.dependency_overrides[get_care_links] = lambda: links
    assert (await client.get(env.url, headers=caregiver)).status_code == 200