from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.application.register_dose import (
    RegisterDoseCommand,
    RegisterDoseUseCase,
)
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    DoseStatus,
    PatientId,
    PrescriptionId,
    ScheduleId,
)
from app.contexts.prescription.interfaces.dependencies import (
    get_next_dose_use_case,
    get_register_dose_use_case,
)
from app.contexts.prescription.interfaces.schemas import (
    DoseLogResponse,
    NextDoseResponse,
    NextDoseSlotResponse,
    RegisterDoseRequest,
)
from app.core.schemas import ErrorResponse
from app.integrations.access import ActingPatient, PathPatient

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])

RegisterDoseDep = Annotated[RegisterDoseUseCase, Depends(get_register_dose_use_case)]


@router.post(
    "/{prescription_id}/dose-logs",
    response_model=DoseLogResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una toma (idempotente)",
    description=(
        "Reintentar con el mismo `client_event_id` y los mismos datos devuelve 200 con el "
        "registro original. Pensado para la sincronización offline. Un cuidador vinculado "
        "debe indicar `patient_id` en la consulta."
    ),
    responses={
        200: {"model": DoseLogResponse, "description": "Reintento idempotente"},
        404: {"model": ErrorResponse, "description": "prescription_not_found, schedule_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "idempotency_conflict, dose_already_registered",
        },
    },
)
async def register_dose(
    prescription_id: UUID,
    body: RegisterDoseRequest,
    patient_id: ActingPatient,
    use_case: RegisterDoseDep,
    response: Response,
) -> DoseLogResponse:
    result = await use_case.execute(
        RegisterDoseCommand(
            patient_id=PatientId(patient_id),
            prescription_id=PrescriptionId(prescription_id),
            schedule_id=ScheduleId(body.schedule_id),
            client_event_id=ClientEventId(body.client_event_id),
            status=DoseStatus(body.status),
            scheduled_for=body.scheduled_for,
            recorded_at=body.recorded_at,
        )
    )
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return DoseLogResponse.from_domain(result.dose_log)


NextDoseDep = Annotated[GetNextDoseUseCase, Depends(get_next_dose_use_case)]

patients_router = APIRouter(prefix="/patients", tags=["patients"])


@patients_router.get(
    "/{patient_id}/next-dose",
    response_model=NextDoseResponse,
    summary="Próxima toma del paciente",
    description=(
        "Devuelve la franja libre más cercana con todos los medicamentos que se toman a esa "
        "hora, o `next_dose: null` si no hay tomas pendientes. Accesible para el paciente y "
        "para sus cuidadores vinculados."
    ),
    responses={403: {"description": "Sin acceso a los datos de ese paciente"}},
)
async def get_next_dose(patient_id: PathPatient, use_case: NextDoseDep) -> NextDoseResponse:
    slot = await use_case.execute(PatientId(patient_id))
    return NextDoseResponse(next_dose=NextDoseSlotResponse.from_domain(slot) if slot else None)