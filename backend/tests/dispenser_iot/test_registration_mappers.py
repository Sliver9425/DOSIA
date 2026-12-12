from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.value_objects import DispenserName, OwnerId
from app.contexts.dispenser_iot.infrastructure.mappers import (
    registration_to_domain,
    registration_to_row,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def test_registration_survives_a_row_roundtrip() -> None:
    registration, _ = DispenserRegistration.register(
        owner_id=OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=T0
    )
    registration.revoke(T0 + timedelta(hours=1))

    restored = registration_to_domain(registration_to_row(registration))

    assert restored == registration  # misma identidad
    assert restored.owner_id == registration.owner_id
    assert restored.name == registration.name
    assert restored.credential_hash == registration.credential_hash
    assert restored.registered_at == T0
    assert restored.revoked_at == T0 + timedelta(hours=1)