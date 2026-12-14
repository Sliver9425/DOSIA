from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.exceptions import AlreadyLinkedError, CareLinkNotFoundError
from app.contexts.caregiving.domain.value_objects import CaregiverId, PatientId
from app.contexts.caregiving.infrastructure.mappers import (
    invitation_to_domain,
    invitation_to_row,
    link_to_domain,
    link_to_row,
)
from app.contexts.caregiving.infrastructure.models import CareInvitationRow, CareLinkRow


class SqlAlchemyCareInvitationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, invitation: CareInvitation) -> None:
        self._session.add(invitation_to_row(invitation))
        await self._session.flush()

    async def get_by_code_hash_for_update(self, code_hash: str) -> CareInvitation | None:
        statement = (
            select(CareInvitationRow)
            .where(CareInvitationRow.code_hash == code_hash)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return invitation_to_domain(row) if row is not None else None

    async def count_pending(self, patient_id: PatientId, now: datetime) -> int:
        statement = (
            select(func.count())
            .select_from(CareInvitationRow)
            .where(
                CareInvitationRow.patient_id == patient_id,
                CareInvitationRow.accepted_at.is_(None),
                CareInvitationRow.expires_at > now,
            )
        )
        return (await self._session.execute(statement)).scalar_one()

    async def save(self, invitation: CareInvitation) -> None:
        row = await self._session.get(CareInvitationRow, invitation.id, populate_existing=True)
        if row is None:
            raise CareLinkNotFoundError("Invitation not found")
        row.accepted_at = invitation.accepted_at
        await self._session.flush()


class SqlAlchemyCareLinkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, link: CareLink) -> None:
        try:
            async with self._session.begin_nested():
                self._session.add(link_to_row(link))
                await self._session.flush()
        except IntegrityError as exc:
            if "uq_care_links_active" in str(exc.orig):
                raise AlreadyLinkedError("Already linked with this patient") from exc
            raise

    async def get_active(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None:
        return await self._find(patient_id, caregiver_id, for_update=False)

    async def get_active_for_update(
        self, patient_id: PatientId, caregiver_id: CaregiverId
    ) -> CareLink | None:
        return await self._find(patient_id, caregiver_id, for_update=True)

    async def list_for_patient(self, patient_id: PatientId) -> list[CareLink]:
        statement = (
            select(CareLinkRow)
            .where(CareLinkRow.patient_id == patient_id, CareLinkRow.revoked_at.is_(None))
            .order_by(CareLinkRow.created_at)
        )
        result = await self._session.execute(statement)
        return [link_to_domain(row) for row in result.scalars()]

    async def list_for_caregiver(self, caregiver_id: CaregiverId) -> list[CareLink]:
        statement = (
            select(CareLinkRow)
            .where(CareLinkRow.caregiver_id == caregiver_id, CareLinkRow.revoked_at.is_(None))
            .order_by(CareLinkRow.created_at)
        )
        result = await self._session.execute(statement)
        return [link_to_domain(row) for row in result.scalars()]

    async def count_for_patient(self, patient_id: PatientId) -> int:
        statement = (
            select(func.count())
            .select_from(CareLinkRow)
            .where(CareLinkRow.patient_id == patient_id, CareLinkRow.revoked_at.is_(None))
        )
        return (await self._session.execute(statement)).scalar_one()

    async def save(self, link: CareLink) -> None:
        row = await self._session.get(CareLinkRow, link.id, populate_existing=True)
        if row is None:
            raise CareLinkNotFoundError("No active link found")
        row.revoked_at = link.revoked_at
        await self._session.flush()

    async def _find(
        self, patient_id: PatientId, caregiver_id: CaregiverId, *, for_update: bool
    ) -> CareLink | None:
        statement = select(CareLinkRow).where(
            CareLinkRow.patient_id == patient_id,
            CareLinkRow.caregiver_id == caregiver_id,
            CareLinkRow.revoked_at.is_(None),
        )
        if for_update:
            statement = statement.with_for_update()
        row = (
            await self._session.execute(statement.execution_options(populate_existing=True))
        ).scalar_one_or_none()
        return link_to_domain(row) if row is not None else None