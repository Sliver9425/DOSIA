from datetime import datetime
from uuid import UUID

from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.exceptions import AlreadyLinkedError
from app.contexts.caregiving.domain.value_objects import CaregiverId, PatientId


class MutableClock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now(self) -> datetime:
        return self.instant


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


class InMemoryInvitationRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, CareInvitation] = {}

    async def add(self, invitation: CareInvitation) -> None:
        self.items[invitation.id] = invitation

    async def get_by_code_hash_for_update(self, code_hash: str) -> CareInvitation | None:
        return next((i for i in self.items.values() if i.code_hash == code_hash), None)

    async def count_pending(self, patient_id: PatientId, now: datetime) -> int:
        return sum(
            1 for i in self.items.values() if i.patient_id == patient_id and i.is_usable(now)
        )

    async def save(self, invitation: CareInvitation) -> None:
        self.items[invitation.id] = invitation


class InMemoryCareLinkRepository:
    def __init__(self) -> None:
        self.items: list[CareLink] = []

    async def add(self, link: CareLink) -> None:
        if await self.get_active(link.patient_id, link.caregiver_id) is not None:
            raise AlreadyLinkedError("already linked")
        self.items.append(link)

    async def get_active(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None:
        return next(
            (
                link
                for link in self.items
                if link.is_active
                and link.patient_id == patient_id
                and link.caregiver_id == caregiver_id
            ),
            None,
        )

    async def get_active_for_update(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None:
        return await self.get_active(patient_id, caregiver_id)

    async def list_for_patient(self, patient_id: PatientId) -> list[CareLink]:
        return [l for l in self.items if l.is_active and l.patient_id == patient_id]

    async def list_for_caregiver(self, caregiver_id: CaregiverId) -> list[CareLink]:
        return [l for l in self.items if l.is_active and l.caregiver_id == caregiver_id]

    async def count_for_patient(self, patient_id: PatientId) -> int:
        return len(await self.list_for_patient(patient_id))

    async def save(self, link: CareLink) -> None:
        return None