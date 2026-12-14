from dataclasses import dataclass

from app.contexts.caregiving.domain.codes import hash_code
from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.exceptions import (
    AlreadyLinkedError,
    CareLimitReachedError,
    CareLinkNotFoundError,
    InvalidInvitationError,
    TooManyAttemptsError,
)
from app.contexts.caregiving.domain.repositories import (
    CareInvitationRepository,
    CareLinkRepository,
)
from app.contexts.caregiving.domain.value_objects import (
    MAX_CAREGIVERS_PER_PATIENT,
    MAX_PENDING_INVITATIONS,
    CaregiverId,
    DisplayName,
    PatientId,
)
from app.core.clock import Clock
from app.core.rate_limit import FailureRateLimiter
from app.core.unit_of_work import UnitOfWork


@dataclass(frozen=True, slots=True)
class InvitationResult:
    invitation: CareInvitation
    code: str  # legible (XXXXX-XXXXX): solo se entrega esta vez


class CreateInvitationUseCase:
    def __init__(
        self, invitations: CareInvitationRepository, uow: UnitOfWork, clock: Clock
    ) -> None:
        self._invitations = invitations
        self._uow = uow
        self._clock = clock

    async def execute(self, patient_id: PatientId, patient_name: str) -> InvitationResult:
        now = self._clock.now()
        if await self._invitations.count_pending(patient_id, now) >= MAX_PENDING_INVITATIONS:
            raise CareLimitReachedError(
                f"A patient cannot have more than {MAX_PENDING_INVITATIONS} pending invitations"
            )
        invitation, code = CareInvitation.create(
            patient_id=patient_id, patient_name=DisplayName(patient_name), now=now
        )
        await self._invitations.add(invitation)
        await self._uow.commit()
        return InvitationResult(invitation, code)


class AcceptInvitationUseCase:
    def __init__(
        self,
        invitations: CareInvitationRepository,
        links: CareLinkRepository,
        uow: UnitOfWork,
        clock: Clock,
        limiter: FailureRateLimiter,
    ) -> None:
        self._invitations = invitations
        self._links = links
        self._uow = uow
        self._clock = clock
        self._limiter = limiter

    async def execute(self, caregiver_id: CaregiverId, code: str, caregiver_name: str) -> CareLink:
        attempts_key = str(caregiver_id)
        if self._limiter.is_blocked(attempts_key):
            raise TooManyAttemptsError("Too many invalid codes, try again later")

        now = self._clock.now()
        name = DisplayName(caregiver_name)
        invitation = await self._invitations.get_by_code_hash_for_update(hash_code(code))
        if invitation is None or not invitation.is_usable(now):
            self._limiter.record_failure(attempts_key)
            raise InvalidInvitationError("Invalid or expired invitation")

        patient_id = invitation.patient_id
        if await self._links.get_active(patient_id, caregiver_id) is not None:
            raise AlreadyLinkedError("Already linked with this patient")  # no consume el código
        if await self._links.count_for_patient(patient_id) >= MAX_CAREGIVERS_PER_PATIENT:
            raise CareLimitReachedError(
                f"A patient cannot have more than {MAX_CAREGIVERS_PER_PATIENT} caregivers"
            )

        link = CareLink.create(
            patient_id=patient_id,
            caregiver_id=caregiver_id,
            patient_name=invitation.patient_name,
            caregiver_name=name,
            now=now,
        )
        invitation.accept(now)
        await self._links.add(link)
        await self._invitations.save(invitation)
        await self._uow.commit()
        return link


class ListCaregiversUseCase:
    def __init__(self, links: CareLinkRepository) -> None:
        self._links = links

    async def execute(self, patient_id: PatientId) -> list[CareLink]:
        return await self._links.list_for_patient(patient_id)


class ListPatientsUseCase:
    def __init__(self, links: CareLinkRepository) -> None:
        self._links = links

    async def execute(self, caregiver_id: CaregiverId) -> list[CareLink]:
        return await self._links.list_for_caregiver(caregiver_id)


class RevokeCareLinkUseCase:
    """Lo usan el paciente (revoca a un cuidador) y el cuidador (se desvincula)."""

    def __init__(self, links: CareLinkRepository, uow: UnitOfWork, clock: Clock) -> None:
        self._links = links
        self._uow = uow
        self._clock = clock

    async def execute(self, patient_id: PatientId, caregiver_id: CaregiverId) -> None:
        link = await self._links.get_active_for_update(patient_id, caregiver_id)
        if link is None:
            raise CareLinkNotFoundError("No active link found")
        link.revoke(self._clock.now())
        await self._links.save(link)
        await self._uow.commit()