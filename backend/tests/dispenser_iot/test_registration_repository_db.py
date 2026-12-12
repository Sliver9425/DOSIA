from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import DeviceAlreadyRegisteredError
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenserName, OwnerId
from app.contexts.dispenser_iot.infrastructure.repositories import (
    SqlAlchemyDispenserRegistrationRepository,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def make_registration(owner_id: OwnerId | None = None) -> tuple[DispenserRegistration, str]:
    return DispenserRegistration.register(
        owner_id=owner_id or OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=T0
    )


async def test_registration_roundtrip_update_and_listing(db_session: AsyncSession) -> None:
    repo = SqlAlchemyDispenserRegistrationRepository(db_session)
    owner = OwnerId(uuid4())
    registration, credential = make_registration(owner)
    await repo.add(registration)

    loaded = await repo.get(registration.id)
    assert loaded is not None
    assert loaded.verify_credential(credential)
    assert [r.id for r in await repo.list_for_owner(owner)] == [registration.id]

    new_credential = registration.rotate_credential()
    await repo.save(registration)
    reloaded = await repo.get_for_update(registration.id)
    assert reloaded is not None
    assert reloaded.verify_credential(new_credential)
    assert not reloaded.verify_credential(credential)

    registration.revoke(T0 + timedelta(hours=1))
    await repo.save(registration)
    assert await repo.list_for_owner(owner) == []
    assert await repo.get_for_update(DeviceId("dosia-unknown")) is None


async def test_duplicate_device_id_is_mapped_to_a_domain_error(db_session: AsyncSession) -> None:
    repo = SqlAlchemyDispenserRegistrationRepository(db_session)
    registration, _ = make_registration()
    await repo.add(registration)
    db_session.expunge_all()  # la unicidad debe detectarla la BD, no el mapa de identidad

    with pytest.raises(DeviceAlreadyRegisteredError):
        await repo.add(registration)