from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.contexts.caregiving.domain.value_objects import CaregiverId, PatientId
from app.contexts.caregiving.interfaces.dependencies import (
    CaregivingUseCases,
    get_caregiving_use_cases,
)
from app.contexts.caregiving.interfaces.schemas import (
    AcceptInvitationRequest,
    CareLinkResponse,
    CreateInvitationRequest,
    InvitationResponse,
)
from app.core.schemas import ErrorResponse
from app.core.security import CaregiverUser, PatientUser, ensure_own_patient

patient_care_router = APIRouter(prefix="/patients", tags=["care"])
caregiver_router = APIRouter(tags=["care"])

UseCasesDep = Annotated[CaregivingUseCases, Depends(get_caregiving_use_cases)]
LINK_NOT_FOUND = {404: {"model": ErrorResponse, "description": "care_link_not_found"}}


@patient_care_router.post(
    "/{patient_id}/care-invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invitar a un cuidador",
    description=(
        "Genera un código de un solo uso, válido 24 horas, que el paciente entrega al cuidador. "
        "**El código solo se muestra en esta respuesta.**"
    ),
    responses={409: {"model": ErrorResponse, "description": "care_limit_reached"}},
)
async def create_invitation(
    patient_id: UUID, body: CreateInvitationRequest, user: PatientUser, use_cases: UseCasesDep
) -> InvitationResponse:
    ensure_own_patient(patient_id, user)
    result = await use_cases.create_invitation.execute(PatientId(patient_id), body.patient_name)
    return InvitationResponse.from_result(result)


@patient_care_router.get(
    "/{patient_id}/caregivers",
    response_model=list[CareLinkResponse],
    summary="Cuidadores con acceso a los datos del paciente",
)
async def list_caregivers(
    patient_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> list[CareLinkResponse]:
    ensure_own_patient(patient_id, user)
    links = await use_cases.list_caregivers.execute(PatientId(patient_id))
    return [CareLinkResponse.from_domain(link) for link in links]


@patient_care_router.delete(
    "/{patient_id}/caregivers/{caregiver_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revocar el acceso de un cuidador",
    responses=LINK_NOT_FOUND,
)
async def revoke_caregiver(
    patient_id: UUID, caregiver_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> Response:
    ensure_own_patient(patient_id, user)
    await use_cases.revoke.execute(PatientId(patient_id), CaregiverId(caregiver_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@caregiver_router.post(
    "/care-invitations/accept",
    response_model=CareLinkResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Aceptar una invitación con su código",
    description=(
        "Vincula al cuidador con el paciente que generó el código. Tras 5 códigos "
        "incorrectos seguidos se bloquea durante 15 minutos (`429 too_many_attempts`)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "invalid_invitation"},
        409: {"model": ErrorResponse, "description": "already_linked, care_limit_reached"},
        429: {"model": ErrorResponse, "description": "too_many_attempts"},
    },
)
async def accept_invitation(
    body: AcceptInvitationRequest, user: CaregiverUser, use_cases: UseCasesDep
) -> CareLinkResponse:
    link = await use_cases.accept_invitation.execute(
        CaregiverId(user.user_id), body.code, body.caregiver_name
    )
    return CareLinkResponse.from_domain(link)


@caregiver_router.get(
    "/caregivers/me/patients",
    response_model=list[CareLinkResponse],
    summary="Pacientes a los que el cuidador tiene acceso",
)
async def list_my_patients(user: CaregiverUser, use_cases: UseCasesDep) -> list[CareLinkResponse]:
    links = await use_cases.list_patients.execute(CaregiverId(user.user_id))
    return [CareLinkResponse.from_domain(link) for link in links]


@caregiver_router.delete(
    "/caregivers/me/patients/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Dejar de cuidar a un paciente",
    responses=LINK_NOT_FOUND,
)
async def leave_patient(
    patient_id: UUID, user: CaregiverUser, use_cases: UseCasesDep
) -> Response:
    await use_cases.revoke.execute(PatientId(patient_id), CaregiverId(user.user_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)