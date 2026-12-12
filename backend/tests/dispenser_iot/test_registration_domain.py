from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.domain.credentials import (
    credential_matches,
    generate_credential,
    hash_credential,
)
from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import (
    InvalidDeviceDataError,
    InvalidStateTransitionError,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    MAX_DISPENSER_NAME_LENGTH,
    DispenserName,
    OwnerId,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def register() -> tuple[DispenserRegistration, str]:
    return DispenserRegistration.register(
        owner_id=OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=T0
    )


def test_register_generates_an_id_and_a_one_time_credential() -> None:
    registration, credential = register()
    assert str(registration.id).startswith("dosia-")
    assert credential.startswith("dsk_")
    assert registration.credential_hash != credential
    assert len(registration.credential_hash) == 64
    assert registration.verify_credential(credential)
    assert not registration.verify_credential(credential + "x")
    assert not registration.verify_credential("")


def test_rotation_invalidates_the_previous_credential() -> None:
    registration, old = register()
    new = registration.rotate_credential()
    assert new != old
    assert registration.verify_credential(new)
    assert not registration.verify_credential(old)


def test_revoked_registration_rejects_credential_and_rotation() -> None:
    registration, credential = register()
    registration.revoke(T0 + timedelta(hours=1))
    assert not registration.is_active
    assert not registration.verify_credential(credential)
    with pytest.raises(InvalidStateTransitionError):
        registration.rotate_credential()

    registration.revoke(T0 + timedelta(hours=5))  # idempotente: conserva la primera fecha
    assert registration.revoked_at == T0 + timedelta(hours=1)


def test_dispenser_name_is_normalized_and_validated() -> None:
    assert DispenserName("  Pastillero   sala ").value == "Pastillero sala"
    for bad in ("", "   ", "x" * (MAX_DISPENSER_NAME_LENGTH + 1)):
        with pytest.raises(InvalidDeviceDataError):
            DispenserName(bad)


def test_credential_helpers() -> None:
    first, second = generate_credential(), generate_credential()
    assert first != second
    assert hash_credential(first) == hash_credential(first)
    assert credential_matches(first, hash_credential(first))
    assert not credential_matches(second, hash_credential(first))