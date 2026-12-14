from collections.abc import Callable
from datetime import UTC, date, datetime, time
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import AsyncClient

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseStatus,
    MedicationName,
    PatientId,
    parse_timezone,
)
from app.contexts.prescription.interfaces.dependencies import get_next_dose_use_case
from tests.prescription.in_memory import (
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

TokenFactory = Callable[..., str]
NOW = datetime(2026, 12, 4, 16, 0, tzinfo=UTC)


def install(
    app: FastAPI,
    prescriptions: list[Prescription],
    dose_logs: InMemoryDoseLogRepository | None = None,
) -> None:
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository(prescriptions),
        dose_logs or InMemoryDoseLogRepository(),
        FixedClock(NOW),
    )
    app.dependency_overrides[get_next_dose_use_case] = lambda: use_case


def make_prescription(patient_id: UUID) -> Prescription:
    return Prescription.create(
        patient_id=PatientId(patient_id),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(time(8, 0))],
    )


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_returns_the_next_slot(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient_id = uuid4()
    install(fastapi_app, [make_prescription(patient_id)])
    response = await client.get(
        f"/api/v1/patients/{patient_id}/next-dose",
        headers=bearer(make_token(sub=str(patient_id))),
    )
    assert response.status_code == 200
    next_dose = response.json()["next_dose"]
    assert next_dose["scheduled_for"] == "2026-12-05T13:00:00Z"
    assert next_dose["items"][0]["medication"] == "Losartán 50 mg"
    assert next_dose["is_overdue"] is False  # 10:00 en Guayaquil


async def test_returns_null_when_nothing_is_pending(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient_id = uuid4()
    install(fastapi_app, [])
    response = await client.get(
        f"/api/v1/patients/{patient_id}/next-dose",
        headers=bearer(make_token(sub=str(patient_id))),
    )
    assert response.status_code == 200
    assert response.json() == {"next_dose": None}


async def test_patient_cannot_read_another_patients_next_dose(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    install(fastapi_app, [])
    response = await client.get(
        f"/api/v1/patients/{uuid4()}/next-dose",
        headers=bearer(make_token(sub=str(uuid4()))),
    )
    assert response.status_code == 403


async def test_caregiver_role_is_rejected(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient_id = uuid4()
    install(fastapi_app, [])
    response = await client.get(
        f"/api/v1/patients/{patient_id}/next-dose",
        headers=bearer(make_token(role="caregiver", sub=str(patient_id))),
    )
    assert response.status_code == 403


async def test_registered_slots_are_not_returned_again(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    patient_id = uuid4()
    prescription = make_prescription(patient_id)
    dose_logs = InMemoryDoseLogRepository()
    await dose_logs.add(
        DoseLog.register(
            prescription_id=prescription.id,
            schedule_id=prescription.schedules[0].id,
            client_event_id=ClientEventId(uuid4()),
            status=DoseStatus.TAKEN,
            scheduled_for=datetime(2026, 12, 5, 13, 0, tzinfo=UTC),
            recorded_at=NOW,
        )
    )
    install(fastapi_app, [prescription], dose_logs)

    response = await client.get(
        f"/api/v1/patients/{patient_id}/next-dose",
        headers=bearer(make_token(sub=str(patient_id))),
    )

    assert response.status_code == 200
    assert response.json()["next_dose"]["scheduled_for"] == "2026-12-06T13:00:00Z"


async def test_a_linked_caregiver_can_read_the_next_dose(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    from app.contexts.caregiving.domain.entities import CareLink
    from app.contexts.caregiving.domain.value_objects import (
        CaregiverId,
        DisplayName,
    )
    from app.contexts.caregiving.domain.value_objects import PatientId as CarePatientId
    from app.integrations.access import get_care_links
    from tests.caregiving.in_memory import InMemoryCareLinkRepository

    patient_id, caregiver_id = uuid4(), uuid4()
    install(fastapi_app, [make_prescription(patient_id)])
    links = InMemoryCareLinkRepository()
    links.items.append(
        CareLink.create(
            patient_id=CarePatientId(patient_id),
            caregiver_id=CaregiverId(caregiver_id),
            patient_name=DisplayName("Abuela"),
            caregiver_name=DisplayName("María"),
            now=NOW,
        )
    )
    fastapi_app.dependency_overrides[get_care_links] = lambda: links

    response = await client.get(
        f"/api/v1/patients/{patient_id}/next-dose",
        headers=bearer(make_token(role="caregiver", sub=str(caregiver_id))),
    )

    assert response.status_code == 200
    assert response.json()["next_dose"] is not None