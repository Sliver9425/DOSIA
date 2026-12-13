from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import InvalidStateTransitionError
from app.contexts.dispenser_iot.domain.value_objects import (
    DeviceId,
    DispenseRequestStatus,
    OwnerId,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def make_request() -> DispenseRequest:
    return DispenseRequest.create(
        device_id=DeviceId("dosia-001"),
        owner_id=OwnerId(uuid4()),
        prescription_id=uuid4(),
        schedule_id=uuid4(),
        scheduled_for=T0,
        pills=1,
        compartment=None,
        requested_at=T0,
    )


def test_request_lifecycle_until_the_pill_is_taken() -> None:
    request = make_request()
    assert request.status is DispenseRequestStatus.REQUESTED
    assert request.occupies_slot

    request.mark_dispensed()
    assert request.status is DispenseRequestStatus.DISPENSED

    taken_at = T0 + timedelta(minutes=2)
    assert request.mark_taken(taken_at) is True
    assert request.status is DispenseRequestStatus.TAKEN
    assert request.taken_at == taken_at

    assert request.mark_taken(taken_at + timedelta(minutes=1)) is False  # repetido
    assert request.taken_at == taken_at
    request.mark_dispensed()  # un evento tardío no hace retroceder el estado
    request.mark_jammed()
    assert request.status is DispenseRequestStatus.TAKEN


def test_jam_and_send_failure_release_the_slot() -> None:
    jammed = make_request()
    jammed.mark_jammed()
    assert not jammed.occupies_slot
    jammed.mark_dispensed()  # el atasco se resolvió y la pastilla salió
    assert jammed.status is DispenseRequestStatus.DISPENSED

    with pytest.raises(InvalidStateTransitionError):
        jammed.mark_failed()  # solo una orden recién enviada puede fallar al enviarse

    failed = make_request()
    failed.mark_failed()
    assert failed.status is DispenseRequestStatus.FAILED
    assert not failed.occupies_slot
    assert failed.mark_taken(T0) is False