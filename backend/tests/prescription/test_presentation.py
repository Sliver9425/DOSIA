from datetime import UTC, date, datetime, time
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.application.prescriptions import (
    CreatePrescriptionCommand,
    CreatePrescriptionUseCase,
    ScheduleInput,
    UpdatePrescriptionCommand,
    UpdatePrescriptionUseCase,
)
from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import InvalidValueError
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    PillColor,
    Presentation,
    Weekday,
    parse_timezone,
)
from app.contexts.prescription.infrastructure.mappers import (
    apply_prescription,
    prescription_to_domain,
    prescription_to_row,
)
from app.contexts.prescription.interfaces.schemas import (
    CreatePrescriptionRequest,
    NextDoseSlotResponse,
    PrescriptionResponse,
    UpdatePrescriptionRequest,
)
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)  # 07:00 en Guayaquil
BLUE_PRESENTATION = Presentation("La de la presión", "Para la presión", PillColor.BLUE)


def prescription_with(presentation: Presentation, patient: PatientId | None = None) -> Prescription:
    return Prescription.create(
        patient_id=patient or PatientId(uuid4()),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(time(8, 0))],
        presentation=presentation,
    )


def test_presentation_is_cleaned_validated_and_optional() -> None:
    assert Presentation() == Presentation(nickname="  ", purpose="", color=None)

    cleaned = Presentation(
        nickname="  la   pastilla \n de la presión ", purpose=" Para la presión ", color=PillColor.BLUE
    )
    assert (cleaned.nickname, cleaned.purpose) == ("la pastilla de la presión", "Para la presión")
    assert Presentation(nickname="💊 Mi pastilla").nickname == "💊 Mi pastilla"

    for invalid in ({"nickname": "x" * 41}, {"purpose": "x" * 81}, {"nickname": "hola\x00"}):
        with pytest.raises(InvalidValueError):
            Presentation(**invalid)


def test_the_display_name_prefers_the_nickname_and_the_presentation_can_change() -> None:
    assert prescription_with(Presentation()).display_name == "Losartán 50 mg"
    named = prescription_with(Presentation(nickname="La pastilla de la presión"))
    assert named.display_name == "La pastilla de la presión"
    named.change_presentation(Presentation())
    assert named.display_name == "Losartán 50 mg"


async def test_create_stores_the_presentation() -> None:
    repo = InMemoryPrescriptionRepository([])
    use_case = CreatePrescriptionUseCase(repo, FakeUnitOfWork(), FixedClock(NOW))

    created = await use_case.execute(
        CreatePrescriptionCommand(
            patient_id=PatientId(uuid4()),
            medication_name="Losartán 50 mg",
            pills=1,
            timezone="America/Guayaquil",
            schedules=(ScheduleInput(time(8, 0), frozenset(Weekday)),),
            nickname="La de la presión",
            purpose="Para la presión",
            color=PillColor.BLUE,
        )
    )

    assert created.presentation == BLUE_PRESENTATION
    stored = await repo.get(created.id)
    assert stored is not None
    assert stored.presentation == BLUE_PRESENTATION


async def test_update_changes_only_what_was_sent_and_an_explicit_null_clears() -> None:
    patient = PatientId(uuid4())
    prescription = prescription_with(BLUE_PRESENTATION, patient)
    update = UpdatePrescriptionUseCase(InMemoryPrescriptionRepository([prescription]), FakeUnitOfWork())

    def command(**fields: object) -> UpdatePrescriptionCommand:
        return UpdatePrescriptionCommand(
            patient_id=patient, prescription_id=prescription.id, **fields  # type: ignore[arg-type]
        )

    assert (await update.execute(command(pills=2))).presentation == BLUE_PRESENTATION  # omitido: igual
    renamed = await update.execute(command(nickname="Nueva", change_nickname=True))
    assert renamed.presentation == Presentation("Nueva", "Para la presión", PillColor.BLUE)
    cleared = await update.execute(
        command(color=None, change_color=True, purpose=None, change_purpose=True)
    )
    assert cleared.presentation == Presentation("Nueva")
    with pytest.raises(InvalidValueError):  # los límites también se aplican al editar
        await update.execute(command(nickname="x" * 41, change_nickname=True))


async def test_next_dose_items_carry_the_plain_language_fields() -> None:
    patient = PatientId(uuid4())
    prescription = prescription_with(BLUE_PRESENTATION, patient)
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]), InMemoryDoseLogRepository(), FixedClock(NOW)
    )

    slot = await use_case.execute(patient)

    assert slot is not None
    [item] = slot.items
    assert (item.medication, item.nickname, item.purpose, item.color) == (
        "Losartán 50 mg", "La de la presión", "Para la presión", PillColor.BLUE,
    )
    [response] = NextDoseSlotResponse.from_domain(slot).items
    assert response.display_name == "La de la presión"
    assert response.color is PillColor.BLUE


def test_responses_expose_display_fields_and_requests_validate_the_palette() -> None:
    body = PrescriptionResponse.from_domain(prescription_with(BLUE_PRESENTATION))
    assert (body.nickname, body.purpose, body.color, body.display_name) == (
        "La de la presión", "Para la presión", PillColor.BLUE, "La de la presión",
    )
    assert PrescriptionResponse.from_domain(prescription_with(Presentation())).display_name == (
        "Losartán 50 mg"
    )

    valid = {
        "medication_name": "Losartán 50 mg",
        "pills": 1,
        "timezone": "America/Guayaquil",
        "schedules": [{"dose_time": "08:00", "days": [0, 1, 2, 3, 4, 5, 6]}],
    }
    assert CreatePrescriptionRequest.model_validate(valid | {"color": "blue"}).color is PillColor.BLUE
    with pytest.raises(ValidationError):
        CreatePrescriptionRequest.model_validate(valid | {"color": "magenta"})

    update = UpdatePrescriptionRequest.model_validate({"color": None})
    assert "color" in update.model_fields_set  # null explícito: se borra
    assert "nickname" not in update.model_fields_set  # omitido: se deja igual


def test_the_presentation_survives_the_row_mapping() -> None:
    prescription = prescription_with(BLUE_PRESENTATION)
    row = prescription_to_row(prescription)
    assert (row.nickname, row.purpose, row.color) == ("La de la presión", "Para la presión", "blue")
    assert prescription_to_domain(row).presentation == BLUE_PRESENTATION

    empty = prescription_to_row(prescription_with(Presentation()))
    assert (empty.nickname, empty.purpose, empty.color) == (None, None, None)
    assert prescription_to_domain(empty).presentation == Presentation()

    apply_prescription(row, prescription_with(Presentation("Otra", None, PillColor.RED)))
    assert (row.nickname, row.purpose, row.color) == ("Otra", None, "red")