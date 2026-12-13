from datetime import UTC, datetime
from uuid import uuid4

from app.contexts.dispenser_iot.application.device_events import (
    DoseDispensedReported,
    DoseTakenReported,
    JamReported,
)
from app.contexts.dispenser_iot.application.dispensing import TrackDispenseUseCase
from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import DoseRecordingFailedError
from app.contexts.dispenser_iot.domain.value_objects import (
    DeviceId,
    DispenseRequestStatus,
    OwnerId,
)
from tests.dispenser_iot.fakes import (
    FakeRecorder,
    FakeUnitOfWork,
    FixedClock,
    InMemoryDispenseRequestRepository,
)

DEVICE = DeviceId("dosia-001")
OTHER_DEVICE = DeviceId("dosia-002")
NOW = datetime(2026, 12, 4, 13, 5, tzinfo=UTC)


def make_request(device_id: DeviceId = DEVICE) -> DispenseRequest:
    return DispenseRequest.create(
        device_id=device_id,
        owner_id=OwnerId(uuid4()),
        prescription_id=uuid4(),
        schedule_id=uuid4(),
        scheduled_for=datetime(2026, 12, 4, 13, 0, tzinfo=UTC),
        pills=1,
        compartment=None,
        requested_at=NOW,
    )


async def make_use_case(
    *requests: DispenseRequest, recorder: FakeRecorder | None = None
) -> tuple[TrackDispenseUseCase, FakeRecorder, FakeUnitOfWork]:
    repo = InMemoryDispenseRequestRepository()
    for request in requests:
        await repo.add(request)
    fake_recorder = recorder or FakeRecorder()
    uow = FakeUnitOfWork()
    return TrackDispenseUseCase(repo, fake_recorder, uow, FixedClock(NOW)), fake_recorder, uow


async def test_dispensed_event_updates_only_the_devices_own_requests() -> None:
    mine, foreign = make_request(), make_request(OTHER_DEVICE)
    use_case, _, _ = await make_use_case(mine, foreign)

    await use_case.execute(DEVICE, DoseDispensedReported(dose_id=mine.id))
    assert mine.status is DispenseRequestStatus.DISPENSED

    await use_case.execute(DEVICE, DoseDispensedReported(dose_id=uuid4()))  # desconocida: se ignora
    await use_case.execute(DEVICE, DoseDispensedReported(dose_id=foreign.id))  # de otro dispositivo
    assert foreign.status is DispenseRequestStatus.REQUESTED


async def test_taken_event_records_the_dose_once() -> None:
    request = make_request()
    use_case, recorder, uow = await make_use_case(request)

    await use_case.execute(DEVICE, DoseTakenReported(dose_id=request.id))
    assert request.status is DispenseRequestStatus.TAKEN
    assert request.taken_at == NOW
    assert recorder.recorded == [(request, NOW)]
    assert uow.commits == 1

    await use_case.execute(DEVICE, DoseTakenReported(dose_id=request.id))  # repetido
    assert len(recorder.recorded) == 1


async def test_a_recording_failure_keeps_the_physical_state() -> None:
    request = make_request()
    recorder = FakeRecorder(error=DoseRecordingFailedError("the prescription changed"))
    use_case, _, uow = await make_use_case(request, recorder=recorder)

    await use_case.execute(DEVICE, DoseTakenReported(dose_id=request.id))  # no lanza

    assert request.status is DispenseRequestStatus.TAKEN
    assert uow.commits == 1


async def test_jam_event_marks_the_request_and_ignores_unlinked_jams() -> None:
    request = make_request()
    use_case, _, _ = await make_use_case(request)

    await use_case.execute(DEVICE, JamReported(dose_id=None))  # sin dose_id: no hay nada que enlazar
    assert request.status is DispenseRequestStatus.REQUESTED

    await use_case.execute(DEVICE, JamReported(dose_id=request.id))
    assert request.status is DispenseRequestStatus.JAMMED