"""Autorización sobre los datos de un paciente.

Un paciente accede a lo suyo; un cuidador, a los pacientes con vínculo activo.
Los casos de uso de cada contexto no cambian: reciben un `patient_id` ya autorizado.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Query, status

from app.contexts.caregiving.domain.repositories import CareLinkRepository
from app.contexts.caregiving.domain.value_objects import CaregiverId, PatientId
from app.contexts.caregiving.infrastructure.repositories import SqlAlchemyCareLinkRepository
from app.core.deps import SessionDep
from app.core.security import AuthenticatedUser, CurrentUser, Role


def get_care_links(session: SessionDep) -> CareLinkRepository:
    return SqlAlchemyCareLinkRepository(session)


LinksDep = Annotated[CareLinkRepository, Depends(get_care_links)]


async def _ensure_access(user: AuthenticatedUser, patient_id: UUID, links: CareLinkRepository) -> None:
    if user.role is Role.PATIENT:
        if user.user_id != patient_id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, detail="Cannot access another patient's data"
            )
        return
    linked = await links.get_active(PatientId(patient_id), CaregiverId(user.user_id))
    if linked is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="No active care link with this patient"
        )


async def authorize_path_patient(
    patient_id: UUID, user: CurrentUser, links: LinksDep
) -> UUID:
    """Rutas `/patients/{patient_id}/...`: el paciente, o un cuidador vinculado."""
    await _ensure_access(user, patient_id, links)
    return patient_id


async def authorize_acting_patient(
    user: CurrentUser,
    links: LinksDep,
    patient_id: Annotated[
        UUID | None,
        Query(description="Obligatorio para cuidadores: paciente en cuyo nombre se actúa"),
    ] = None,
) -> UUID:
    """Rutas de un recurso (`/prescriptions/{id}`...): resuelve en nombre de qué paciente se actúa."""
    if user.role is Role.PATIENT:
        if patient_id is not None and patient_id != user.user_id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, detail="Cannot access another patient's data"
            )
        return user.user_id
    if patient_id is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Caregivers must specify the patient_id query parameter",
        )
    await _ensure_access(user, patient_id, links)
    return patient_id


PathPatient = Annotated[UUID, Depends(authorize_path_patient)]
ActingPatient = Annotated[UUID, Depends(authorize_acting_patient)]