from datetime import datetime
from typing import Protocol

from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, PatientId


class CareInvitationRepository(Protocol):
    async def add(self, invitation: CareInvitation) -> None: ...

    async def get_by_code_hash_for_update(self, code_hash: str) -> CareInvitation | None:
        """Bloquea la invitación hasta el commit: un código no puede aceptarse dos veces."""

    async def count_pending(self, patient_id: PatientId, now: datetime) -> int:
        """Invitaciones sin aceptar y no expiradas."""

    async def save(self, invitation: CareInvitation) -> None: ...


class CareLinkRepository(Protocol):
    async def add(self, link: CareLink) -> None:
        """Lanza AlreadyLinkedError si ya hay un vínculo activo con ese cuidador."""

    async def get_active(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None: ...

    async def get_active_for_update(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None: ...

    async def list_for_patient(self, patient_id: PatientId) -> list[CareLink]:
        """Vínculos activos del paciente."""

    async def list_for_caregiver(self, caregiver_id: CaregiverId) -> list[CareLink]:
        """Vínculos activos del cuidador."""

    async def count_for_patient(self, patient_id: PatientId) -> int: ...

    async def save(self, link: CareLink) -> None: ...