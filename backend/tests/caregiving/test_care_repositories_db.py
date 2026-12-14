from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.caregiving.domain.codes import hash_code
from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.exceptions import AlreadyLinkedError
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.contexts.caregiving.infrastructure.repositories import (
    SqlAlchemyCareInvitationRepository,
    SqlAlchemyCareLinkRepository,
)

NOW = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def new_link(patient: PatientId, caregiver: CaregiverId) -> CareLink:
    return CareLink.create(
        patient_id=patient,
        caregiver_id=caregiver,
        patient_name=DisplayName("Abuela"),
        caregiver_name=DisplayName("María"),
        now=NOW,
    )


async def test_invitations_roundtrip_and_pending_count(db_session: AsyncSession) -> None:
    repo = SqlAlchemyCareInvitationRepository(db_session)
    patient = PatientId(uuid4())
    invitation, code = CareInvitation.create(
        patient_id=patient, patient_name=DisplayName("Abuela"), now=NOW
    )
    await repo.add(invitation)
    assert await repo.count_pending(patient, NOW) == 1

    loaded = await repo.get_by_code_hash_for_update(hash_code(code))
    assert loaded is not None
    assert loaded.id == invitation.id
    assert await repo.get_by_code_hash_for_update(hash_code("ZZZZZ-ZZZZZ")) is None

    loaded.accept(NOW + timedelta(hours=1))
    await repo.save(loaded)
    assert await repo.count_pending(patient, NOW) == 0


async def test_links_are_unique_while_active_and_can_be_relinked(
    db_session: AsyncSession,
) -> None:
    repo = SqlAlchemyCareLinkRepository(db_session)
    patient, caregiver = PatientId(uuid4()), CaregiverId(uuid4())
    link = new_link(patient, caregiver)
    await repo.add(link)

    with pytest.raises(AlreadyLinkedError):
        await repo.add(new_link(patient, caregiver))
    assert [l.id for l in await repo.list_for_patient(patient)] == [link.id]
    assert [l.id for l in await repo.list_for_caregiver(caregiver)] == [link.id]
    assert await repo.count_for_patient(patient) == 1

    active = await repo.get_active_for_update(patient, caregiver)
    assert active is not None
    active.revoke(NOW)
    await repo.save(active)
    assert await repo.get_active(patient, caregiver) is None

    await repo.add(new_link(patient, caregiver))  # tras la baja se puede volver a vincular