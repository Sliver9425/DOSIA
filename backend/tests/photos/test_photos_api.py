from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.contexts.photos.application.photos import (
    AttachPhotoUseCase,
    DeletePhotoUseCase,
    DetachPhotoUseCase,
    GetPhotoUseCase,
    ListPrescriptionPhotosUseCase,
    UploadPhotoUseCase,
)
from app.contexts.photos.interfaces.dependencies import PhotoUseCases, get_photo_use_cases
from app.integrations.access import get_care_links
from tests.caregiving.in_memory import InMemoryCareLinkRepository
from tests.photos.fakes import FakeOwnership, FakeProcessor, FakeStorage, InMemoryPhotoRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@dataclass
class Env:
    patient_id: UUID
    prescription_id: UUID
    storage: FakeStorage
    headers: dict[str, str]
    make_token: TokenFactory

    def upload_url(self) -> str:
        return f"/api/v1/patients/{self.patient_id}/photos"


@pytest.fixture
def env(fastapi_app: FastAPI, make_token: TokenFactory) -> Env:
    patient_id, prescription_id = uuid4(), uuid4()
    photos, storage, ownership = InMemoryPhotoRepository(), FakeStorage(), FakeOwnership()
    ownership.owned.add((patient_id, prescription_id))
    uow, clock = FakeUnitOfWork(), FixedClock(T0)
    use_cases = PhotoUseCases(
        upload=UploadPhotoUseCase(photos, storage, FakeProcessor(), uow, clock),
        get=GetPhotoUseCase(photos, storage, clock, 300),
        list_for_prescription=ListPrescriptionPhotosUseCase(photos, ownership, storage, clock, 300),
        attach=AttachPhotoUseCase(photos, ownership, uow),
        detach=DetachPhotoUseCase(photos, ownership, uow),
        delete=DeletePhotoUseCase(photos, storage, uow),
    )
    fastapi_app.dependency_overrides[get_photo_use_cases] = lambda: use_cases
    headers = {"Authorization": f"Bearer {make_token(sub=str(patient_id))}"}
    return Env(patient_id, prescription_id, storage, headers, make_token)


async def upload(client: AsyncClient, env: Env, content: bytes = b"image", kind: str = "box") -> dict:
    response = await client.post(
        env.upload_url(),
        data={"kind": kind},
        files={"file": ("foto.jpg", content, "image/jpeg")},
        headers=env.headers,
    )
    assert response.status_code == 201
    return response.json()


async def test_upload_returns_a_temporary_url_and_validates_the_input(
    client: AsyncClient, env: Env
) -> None:
    body = await upload(client, env, kind="prescription")
    assert body["kind"] == "prescription"
    assert body["url"].startswith("https://storage.test/")
    assert len(env.storage.objects) == 1

    wrong_kind = await client.post(
        env.upload_url(), data={"kind": "selfie"}, files={"file": ("f.jpg", b"x", "image/jpeg")},
        headers=env.headers,
    )
    assert wrong_kind.status_code == 422
    bad_image = await client.post(
        env.upload_url(), data={"kind": "box"}, files={"file": ("f.jpg", b"bad", "image/jpeg")},
        headers=env.headers,
    )
    assert bad_image.status_code == 422
    assert bad_image.json()["error"]["code"] == "invalid_image"
    too_big = await client.post(
        env.upload_url(), data={"kind": "box"},
        files={"file": ("f.jpg", b"x" * 8_000_001, "image/jpeg")}, headers=env.headers,
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "photo_too_large"


async def test_attach_list_detach_and_delete_flow(client: AsyncClient, env: Env) -> None:
    photo = await upload(client, env)
    link_url = f"/api/v1/prescriptions/{env.prescription_id}/photos/{photo['id']}"

    assert (await client.put(link_url, headers=env.headers)).status_code == 204
    listed = await client.get(f"/api/v1/prescriptions/{env.prescription_id}/photos", headers=env.headers)
    assert [p["id"] for p in listed.json()] == [photo["id"]]

    assert (await client.delete(link_url, headers=env.headers)).status_code == 204
    again = await client.get(f"/api/v1/prescriptions/{env.prescription_id}/photos", headers=env.headers)
    assert again.json() == []

    fresh = await client.get(f"/api/v1/photos/{photo['id']}", headers=env.headers)
    assert fresh.status_code == 200
    assert (await client.delete(f"/api/v1/photos/{photo['id']}", headers=env.headers)).status_code == 204
    assert env.storage.objects == {}
    assert (await client.get(f"/api/v1/photos/{photo['id']}", headers=env.headers)).status_code == 404


async def test_other_patients_and_unlinked_caregivers_have_no_access(
    fastapi_app: FastAPI, client: AsyncClient, env: Env
) -> None:
    photo = await upload(client, env)
    intruder = {"Authorization": f"Bearer {env.make_token(sub=str(uuid4()))}"}
    denied = await client.get(f"/api/v1/photos/{photo['id']}", headers=intruder)
    assert denied.status_code == 404
    assert denied.json()["error"]["code"] == "photo_not_found"
    foreign_prescription = await client.get(
        f"/api/v1/prescriptions/{env.prescription_id}/photos", headers=intruder
    )
    assert foreign_prescription.status_code == 404
    assert foreign_prescription.json()["error"]["code"] == "prescription_not_found"

    caregiver_id = uuid4()
    caregiver = {"Authorization": f"Bearer {env.make_token(role='caregiver', sub=str(caregiver_id))}"}
    url = f"/api/v1/photos/{photo['id']}?patient_id={env.patient_id}"
    assert (await client.get(url, headers=caregiver)).status_code == 403  # sin vínculo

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
    assert (await client.get(url, headers=caregiver)).status_code == 200  # vinculado


async def test_unavailable_storage_returns_503(client: AsyncClient, env: Env) -> None:
    env.storage.fail_put = True
    response = await client.post(
        env.upload_url(), data={"kind": "box"}, files={"file": ("f.jpg", b"x", "image/jpeg")},
        headers=env.headers,
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_unavailable"