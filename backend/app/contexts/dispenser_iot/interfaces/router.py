from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId
from app.contexts.dispenser_iot.interfaces.dependencies import (
    DispenserUseCases,
    get_dispenser_use_cases,
)
from app.contexts.dispenser_iot.interfaces.schemas import (
    DispenserCredentialResponse,
    DispenserResponse,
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