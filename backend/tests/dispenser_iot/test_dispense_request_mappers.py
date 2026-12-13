from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.value_objects import (
    DeviceId,
    DispenseRequestStatus,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.mappers import request_to_domain, request_to_row

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def test_dispense_request_survives_a_row_roundtrip() -> None:
    request = DispenseRequest.create(
        device_id=DeviceId("dosia-001"),
        owner_id=OwnerId(uuid4()),
        prescription_id=uuid4(),
        schedule_id=uuid4(),
        scheduled_for=T0,
        pills=2,
        compartment=4,
        requested_at=T0 + timedelta(minutes=1),
    )
    request.mark_taken(T0 + timedelta(minutes=5))

    restored = request_to_domain(request_to_row(request))

    assert restored.id == request.id
    assert restored.device_id == request.device_id
    assert restored.owner_id == request.owner_id
    assert (restored.prescription_id, restored.schedule_id) == (
        request.prescription_id,
        request.schedule_id,
    )
    assert restored.scheduled_for == T0
    assert (restored.pills, restored.compartment) == (2, 4)
    assert restored.status is DispenseRequestStatus.TAKEN
    assert restored.taken_at == T0 + timedelta(minutes=5)