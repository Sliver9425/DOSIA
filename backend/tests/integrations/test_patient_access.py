from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.integrations.access import ActingPatient, PathPatient, get_care_links
from tests.caregiving.in_memory import InMemoryCareLinkRepository

TokenFactory = Callable[..., str]
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def link_pair(app: FastAPI, patient: UUID, caregiver: UUID) -> CareLink:
    links = InMemoryCareLinkRepository()
    link = CareLink.create(
        patient_id=PatientId(patient),
        caregiver_id=CaregiverId(caregiver),
        patient_name=DisplayName("Abuela"),
        caregiver_name=DisplayName("María"),
        now=T0,
    )
    links.items.append(link)
    app.dependency_overrides[get_care_links] = lambda: links
    return link


def add_probes(app: FastAPI) -> None:
    async def path_probe(patient_id: PathPatient) -> dict[str, str]:
        return {"patient_id": str(patient_id)}

    async def acting_probe(patient_id: ActingPatient) -> dict[str, str]:
        return {"patient_id": str(patient_id)}

    app.add_api_route("/_probe/patients/{patient_id}", path_probe)
    app.add_api_route("/_probe/acting", acting_probe)


async def test_path_scope_allows_the_patient_and_linked_caregivers_only(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient, caregiver, stranger = uuid4(), uuid4(), uuid4()
    link = link_pair(fastapi_app, patient, caregiver)
    add_probes(fastapi_app)
    url = f"/_probe/patients/{patient}"

    own = await client.get(url, headers=bearer(make_token(sub=str(patient))))
    assert own.status_code == 200
    other_patient = await client.get(url, headers=bearer(make_token(sub=str(stranger))))
    assert other_patient.status_code == 403

    linked = await client.get(url, headers=bearer(make_token(role="caregiver", sub=str(caregiver))))
    assert linked.status_code == 200
    unlinked = await client.get(url, headers=bearer(make_token(role="caregiver", sub=str(stranger))))
    assert unlinked.status_code == 403

    link.revoke(T0)  # al revocar, el acceso se corta de inmediato
    revoked = await client.get(url, headers=bearer(make_token(role="caregiver", sub=str(caregiver))))
    assert revoked.status_code == 403


async def test_acting_scope_resolves_on_behalf_of_which_patient(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient, caregiver, stranger = uuid4(), uuid4(), uuid4()
    link_pair(fastapi_app, patient, caregiver)
    add_probes(fastapi_app)
    patient_headers = bearer(make_token(sub=str(patient)))
    caregiver_headers = bearer(make_token(role="caregiver", sub=str(caregiver)))

    assert (await client.get("/_probe/acting", headers=patient_headers)).json() == {
        "patient_id": str(patient)
    }
    own_query = await client.get(f"/_probe/acting?patient_id={patient}", headers=patient_headers)
    assert own_query.status_code == 200
    other_query = await client.get(f"/_probe/acting?patient_id={stranger}", headers=patient_headers)
    assert other_query.status_code == 403

    missing = await client.get("/_probe/acting", headers=caregiver_headers)
    assert missing.status_code == 422  # un cuidador debe indicar el paciente
    linked = await client.get(f"/_probe/acting?patient_id={patient}", headers=caregiver_headers)
    assert linked.json() == {"patient_id": str(patient)}
    unlinked = await client.get(f"/_probe/acting?patient_id={stranger}", headers=caregiver_headers)
    assert unlinked.status_code == 403