from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.contexts.dispenser_iot.application.dispensing import (
    RequestDispenseCommand,
    RequestDispenseUseCase,
)
from app.contexts.dispenser_iot.application.status import GetDispenserStatusUseCase
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId
from app.contexts.dispenser_iot.interfaces.dependencies import (
    DispenserUseCases,
    get_dispenser_status_use_case,
    get_dispenser_use_cases,
    get_request_dispense_use_case,
)
from app.contexts.dispenser_iot.interfaces.schemas import (
    DispenseOrderRequest,
    DispenseOrderResponse,
    DispenserCredentialResponse,
    DispenserResponse,
    DispenserStatusResponse,
    RegisterDispenserRequest,
)
from app.core.schemas import ErrorResponse
from app.core.security import PatientUser, ensure_own_patient

patient_dispensers_router = APIRouter(prefix="/patients", tags=["dispensers"])
dispensers_router = APIRouter(prefix="/dispensers", tags=["dispensers"])

UseCasesDep = Annotated[DispenserUseCases, Depends(get_dispenser_use_cases)]
NOT_FOUND = {404: {"model": ErrorResponse, "description": "dispenser_not_found"}}


@patient_dispensers_router.post(
    "/{patient_id}/dispensers",
    response_model=DispenserCredentialResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un pastillero",
    description=(
        "Devuelve el `device_id` y la `credential` del dispositivo. "
        "La credencial **solo se muestra en esta respuesta**."
    ),
    responses={409: {"model": ErrorResponse, "description": "dispenser_limit_reached"}},
)
async def register_dispenser(
    patient_id: UUID, body: RegisterDispenserRequest, user: PatientUser, use_cases: UseCasesDep
) -> DispenserCredentialResponse:
    ensure_own_patient(patient_id, user)
    result = await use_cases.register.execute(OwnerId(patient_id), body.name)
    return DispenserCredentialResponse.from_result(result)


@patient_dispensers_router.get(
    "/{patient_id}/dispensers",
    response_model=list[DispenserResponse],
    summary="Listar los pastilleros activos del paciente",
)
async def list_dispensers(
    patient_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> list[DispenserResponse]:
    ensure_own_patient(patient_id, user)
    registrations = await use_cases.list_all.execute(OwnerId(patient_id))
    return [DispenserResponse.from_domain(r) for r in registrations]


@dispensers_router.post(
    "/{device_id}/credential/rotate",
    response_model=DispenserCredentialResponse,
    summary="Generar una credencial nueva",
    description=(
        "Invalida la credencial anterior y corta la conexión abierta del pastillero. "
        "La nueva credencial solo se muestra en esta respuesta."
    ),
    responses=NOT_FOUND,
)
async def rotate_credential(
    device_id: str, user: PatientUser, use_cases: UseCasesDep
) -> DispenserCredentialResponse:
    result = await use_cases.rotate.execute(OwnerId(user.user_id), DeviceId(device_id))
    return DispenserCredentialResponse.from_result(result)


@dispensers_router.delete(
    "/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Dar de baja un pastillero",
    description="Invalida su credencial y corta la conexión abierta.",
    responses=NOT_FOUND,
)
async def revoke_dispenser(device_id: str, user: PatientUser, use_cases: UseCasesDep) -> Response:
    await use_cases.revoke.execute(OwnerId(user.user_id), DeviceId(device_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

RequestDispenseDep = Annotated[RequestDispenseUseCase, Depends(get_request_dispense_use_case)]


@dispensers_router.post(
    "/{device_id}/dispense",
    response_model=DispenseOrderResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ordenar al pastillero que dispense un medicamento",
    description=(
        "Envía `DISPENSE_DOSE` al pastillero. Dispensa **un medicamento** por llamada: "
        "para una franja con varios, llamar una vez por cada uno. Cuando el paciente retira "
        "la pastilla, la toma se registra automáticamente con origen `dispenser`."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "dispenser_not_found, planned_dose_not_found"},
        409: {
            "model": ErrorResponse,
            "description": (
                "dispenser_unavailable, device_not_connected, "
                "dispense_already_requested, dose_already_completed"
            ),
        },
    },
)
async def request_dispense(
    device_id: str,
    body: DispenseOrderRequest,
    user: PatientUser,
    use_case: RequestDispenseDep,
) -> DispenseOrderResponse:
    request = await use_case.execute(
        RequestDispenseCommand(
            owner_id=OwnerId(user.user_id),
            device_id=DeviceId(device_id),
            prescription_id=body.prescription_id,
            schedule_id=body.schedule_id,
            scheduled_for=body.scheduled_for,
            compartment=body.compartment,
        )
    )
    return DispenseOrderResponse.from_domain(request)


StatusDep = Annotated[GetDispenserStatusUseCase, Depends(get_dispenser_status_use_case)]


@dispensers_router.get(
    "/{device_id}/status",
    response_model=DispenserStatusResponse,
    summary="Estado del pastillero y batería en días",
    description=(
        "`status`: idle, dispensing, jammed, low_battery o disconnected. "
        "`battery_days_remaining` es null mientras no haya datos suficientes."
    ),
    responses=NOT_FOUND,
)
async def get_dispenser_status(
    device_id: str, user: PatientUser, use_case: StatusDep
) -> DispenserStatusResponse:
    view = await use_case.execute(OwnerId(user.user_id), DeviceId(device_id))
    return DispenserStatusResponse.from_view(view)