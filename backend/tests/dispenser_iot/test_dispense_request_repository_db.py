from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import DispenseRequest, DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import DispenseAlreadyRequestedError
from app.contexts.dispenser_iot.domain.value_objects import (
    DispenseRequestStatus,
    DispenserName,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.dispense_repository import (
    SqlAlchemyDispenseRequestRepository,
)
from app.contexts.dispenser_iot.infrastructure.repositories import (
    SqlAlchemyDispenserRegistrationRepository,
)

SLOT = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


async def register_device(session: AsyncSession) -> DispenserRegistration:
    registration, _ = DispenserRegistration.register(
        owner_id=OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=SLOT
    )
    await SqlAlchemyDispenserRegistrationRepository(session).add(registration)
    return registration


def new_request(
    registration: DispenserRegistration, prescription_id: UUID, schedule_id: UUID
) -> DispenseRequest:
    return DispenseRequest.create(
        device_id=registration.id,
        owner_id=registration.owner_id,
        prescription_id=prescription_id,
        schedule_id=schedule_id,
        scheduled_for=SLOT,
        pills=1,
        compartment=None,
        requested_at=SLOT,
    )


async def test_request_roundtrip_and_transitions(db_session: AsyncSession) -> None:
    registration = await register_device(db_session)
    repo = SqlAlchemyDispenseRequestRepository(db_session)
    prescription_id, schedule_id = uuid4(), uuid4()
    request = new_request(registration, prescription_id, schedule_id)
    await repo.add(request)

    loaded = await repo.get_for_update(request.id)
    assert loaded is not None
    assert loaded.status is DispenseRequestStatus.REQUESTED
    assert loaded.scheduled_for == SLOT
    open_request = await repo.find_open_for_slot(prescription_id, schedule_id, SLOT)
    assert open_request is not None
    assert open_request.id == request.id

    request.mark_dispensed()
    request.mark_taken(SLOT + timedelta(hours=1))
    await repo.save(request)
    reloaded = await repo.get(request.id)
    assert reloaded is not None
    assert reloaded.status is DispenseRequestStatus.TAKEN
    assert reloaded.taken_at == SLOT + timedelta(hours=1)
    assert await repo.get(uuid4()) is None


async def test_only_one_open_request_per_slot_and_failed_ones_release_it(
    db_session: AsyncSession,
) -> None:
    registration = await register_device(db_session)
    repo = SqlAlchemyDispenseRequestRepository(db_session)
    prescription_id, schedule_id = uuid4(), uuid4()
    first = new_request(registration, prescription_id, schedule_id)
    await repo.add(first)

    with pytest.raises(DispenseAlreadyRequestedError):
        await repo.add(new_request(registration, prescription_id, schedule_id))

    first.mark_failed()
    await repo.save(first)
    await repo.add(new_request(registration, prescription_id, schedule_id))  # ya se permite