from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenserName, OwnerId
from app.contexts.dispenser_iot.infrastructure.models import DispenserRow


def registration_to_row(registration: DispenserRegistration) -> DispenserRow:
    return DispenserRow(
        device_id=registration.id.value,
        owner_id=registration.owner_id,
        name=registration.name.value,
        credential_hash=registration.credential_hash,
        registered_at=registration.registered_at,
        revoked_at=registration.revoked_at,
    )


def registration_to_domain(row: DispenserRow) -> DispenserRegistration:
    return DispenserRegistration(
        id=DeviceId(row.device_id),
        owner_id=OwnerId(row.owner_id),
        name=DispenserName(row.name),
        credential_hash=row.credential_hash,
        registered_at=row.registered_at,
        revoked_at=row.revoked_at,
    )


def apply_registration(row: DispenserRow, registration: DispenserRegistration) -> None:
    row.name = registration.name.value
    row.credential_hash = registration.credential_hash
    row.revoked_at = registration.revoked_at