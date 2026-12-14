from app.contexts.dispenser_iot.domain.entities import (
    DispenseRequest,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenseRequestStatus,
    DispenserName,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.models import (
    DispenseRequestRow,
    DispenserRow,
    TelemetrySampleRow,
)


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


def request_to_row(request: DispenseRequest) -> DispenseRequestRow:
    return DispenseRequestRow(
        id=request.id,
        device_id=request.device_id.value,
        owner_id=request.owner_id,
        prescription_id=request.prescription_id,
        schedule_id=request.schedule_id,
        scheduled_for=request.scheduled_for,
        pills=request.pills,
        compartment=request.compartment,
        status=request.status.value,
        requested_at=request.requested_at,
        taken_at=request.taken_at,
    )


def request_to_domain(row: DispenseRequestRow) -> DispenseRequest:
    return DispenseRequest(
        id=row.id,
        device_id=DeviceId(row.device_id),
        owner_id=OwnerId(row.owner_id),
        prescription_id=row.prescription_id,
        schedule_id=row.schedule_id,
        scheduled_for=row.scheduled_for,
        pills=row.pills,
        compartment=row.compartment,
        requested_at=row.requested_at,
        status=DispenseRequestStatus(row.status),
        taken_at=row.taken_at,
    )


def apply_request(row: DispenseRequestRow, request: DispenseRequest) -> None:
    row.status = request.status.value
    row.taken_at = request.taken_at


def sample_to_domain(row: TelemetrySampleRow) -> TelemetryReading:
    return TelemetryReading(
        device_id=DeviceId(row.device_id),
        battery=BatteryLevel(row.battery_percent),
        state=OperationalState(row.state),
        recorded_at=row.recorded_at,
    )