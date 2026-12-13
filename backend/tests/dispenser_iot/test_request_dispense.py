
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.contexts.dispenser_iot.application.dispensing import (
    RequestDispenseCommand,
    RequestDispenseUseCase,
)
from app.contexts.dispenser_iot.domain.entities import (
    Dispenser,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.exceptions import (
    DeviceNotConnectedError,
    DispenseAlreadyRequestedError,
    DispenserNotFoundError,
    DispenserUnavailableError,
    DoseAlreadyCompletedError,
    PlannedDoseNotFoundError,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenseRequestStatus,
    DispenserName,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from tests.dispenser_iot.fakes import (
    FakeDosePlan,
    FakeGateway,
    FakeUnitOfWork,
    FixedClock,
    InMemoryDispenseRequestRepository,
    InMemoryRegistrationRepository,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
SLOT = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class Ctx:
    owner_id: OwnerId
    device_id: DeviceId
    prescription_id: UUID
    schedule_id: UUID
    registrations: InMemoryRegistrationRepository
    requests: InMemoryDispenseRequestRepository
    states: InMemoryDispenserStateStore
    gateway: FakeGateway
    uow: FakeUnitOfWork
    use_case: RequestDispenseUseCase

    def command(self, **overrides: Any) -> RequestDispenseCommand:
        params: dict[str, Any] = {
            "owner_id": self.owner_id,
            "device_id": self.device_id,
            "prescription_id": self.prescription_id,
            "schedule_id": self.schedule_id,
            "scheduled_for": SLOT,
        }
        params.update(overrides)
        return RequestDispenseCommand(**params)


async def make_ctx(
    *,
    plan: FakeDosePlan | None = None,
    gateway: FakeGateway | None = None,
    dispenser_state: OperationalState | None = OperationalState.IDLE,
) -> Ctx:
    """`dispenser_state=None` deja el pastillero sin señal (nunca visto)."""
    owner_id = OwnerId(uuid4())
    registration, _ = DispenserRegistration.register(
        owner_id=owner_id, name=DispenserName("Sala"), registered_at=T0
    )
    registrations = InMemoryRegistrationRepository()
    registrations.items[registration.id] = registration
    states = InMemoryDispenserStateStore()
    if dispenser_state is not None:
        dispenser = Dispenser(id=registration.id)
        dispenser.record_heartbeat(
            TelemetryReading(
                device_id=registration.id,
                battery=BatteryLevel(80),
                state=dispenser_state,
                recorded_at=T0,
            )
        )
        await states.save(dispenser)
    requests = InMemoryDispenseRequestRepository()
    fake_gateway = gateway or FakeGateway()
    uow = FakeUnitOfWork()
    use_case = RequestDispenseUseCase(
        registrations=registrations,
        requests=requests,
        plan=plan or FakeDosePlan(),
        states=states,
        gateway=fake_gateway,
        uow=uow,
        clock=FixedClock(T0 + timedelta(seconds=10)),
    )
    return Ctx(
        owner_id=owner_id,
        device_id=registration.id,
        prescription_id=uuid4(),
        schedule_id=uuid4(),
        registrations=registrations,
        requests=requests,
        states=states,
        gateway=fake_gateway,
        uow=uow,
        use_case=use_case,
    )


async def test_dispense_creates_the_request_and_sends_the_command() -> None:
    ctx = await make_ctx(plan=FakeDosePlan(pills=2))
    request = await ctx.use_case.execute(ctx.command(compartment=3))

    assert request.status is DispenseRequestStatus.REQUESTED
    assert request.pills == 2
    assert ctx.requests.items[request.id] is request
    assert ctx.uow.commits == 1
    [(device, order)] = ctx.gateway.dispensed
    assert device == ctx.device_id
    assert (order.dose_id, order.pills, order.compartment) == (request.id, 2, 3)
    dispenser = await ctx.states.get(ctx.device_id)
    assert dispenser is not None
    assert dispenser.state is OperationalState.DISPENSING


async def test_only_the_active_owner_can_dispense() -> None:
    ctx = await make_ctx()
    registration = ctx.registrations.items[ctx.device_id]
    attempts = (
        ctx.command(owner_id=OwnerId(uuid4())),
        ctx.command(device_id=DeviceId("dosia-unknown")),
    )
    for command in attempts:
        with pytest.raises(DispenserNotFoundError):
            await ctx.use_case.execute(command)

    registration.revoke(T0)
    with pytest.raises(DispenserNotFoundError):
        await ctx.use_case.execute(ctx.command())
    assert ctx.gateway.dispensed == []
    assert ctx.requests.items == {}


async def test_plan_errors_stop_the_dispense() -> None:
    for error in (PlannedDoseNotFoundError("x"), DoseAlreadyCompletedError("x")):
        ctx = await make_ctx(plan=FakeDosePlan(error=error))
        with pytest.raises(type(error)):
            await ctx.use_case.execute(ctx.command())
        assert ctx.gateway.dispensed == []
        assert ctx.requests.items == {}


async def test_unavailable_dispenser_creates_nothing() -> None:
    for state in (None, OperationalState.JAMMED, OperationalState.DISPENSING):
        ctx = await make_ctx(dispenser_state=state)  # None = sin señal
        with pytest.raises(DispenserUnavailableError):
            await ctx.use_case.execute(ctx.command())
        assert ctx.requests.items == {}
        assert ctx.gateway.dispensed == []


async def test_a_slot_cannot_have_two_open_requests() -> None:
    ctx = await make_ctx()
    await ctx.use_case.execute(ctx.command())
    dispenser = await ctx.states.get(ctx.device_id)
    assert dispenser is not None
    dispenser.state = OperationalState.IDLE  # el dispositivo terminó de dispensar

    with pytest.raises(DispenseAlreadyRequestedError):
        await ctx.use_case.execute(ctx.command())
    assert len(ctx.gateway.dispensed) == 1


async def test_send_failure_marks_the_request_failed_and_allows_a_retry() -> None:
    gateway = FakeGateway(fail_dispense=True)
    ctx = await make_ctx(gateway=gateway)

    with pytest.raises(DeviceNotConnectedError):
        await ctx.use_case.execute(ctx.command())

    [failed] = ctx.requests.items.values()
    assert failed.status is DispenseRequestStatus.FAILED
    dispenser = await ctx.states.get(ctx.device_id)
    assert dispenser is not None
    assert dispenser.state is OperationalState.IDLE
    assert ctx.uow.commits == 2

    gateway.fail_dispense = False  # una orden fallida no ocupa la franja
    retry = await ctx.use_case.execute(ctx.command())
    assert retry.status is DispenseRequestStatus.REQUESTED
    assert retry.id != failed.id