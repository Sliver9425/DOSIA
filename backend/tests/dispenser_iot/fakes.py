import asyncio
from datetime import UTC, datetime
from uuid import UUID

from app.contexts.dispenser_iot.domain.entities import (
    DispenseRequest,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.exceptions import (
    DeviceAlreadyRegisteredError,
    DeviceNotConnectedError,
    DispenseAlreadyRequestedError,
)
from app.contexts.dispenser_iot.domain.ports import PlannedDose
from app.contexts.dispenser_iot.domain.value_objects import (
    OPEN_DISPENSE_STATUSES,
    DeviceId,
    DispenseCommand,
    OwnerId,
)


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


class FakeWebSocket:
    """Doble mínimo de WebSocket: registra lo enviado y cómo se cerró."""

    def __init__(self, *, fail_with: Exception | None = None, delay: float = 0.0) -> None:
        self.sent: list[str] = []
        self.closed: tuple[int, str] | None = None
        self._fail_with = fail_with
        self._delay = delay

    async def send_text(self, data: str) -> None:
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._fail_with is not None:
            raise self._fail_with
        self.sent.append(data)

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        self.closed = (code, reason or "")


class TracingWebSocket(FakeWebSocket):
    """Registra inicio y fin de cada envío para detectar envíos solapados."""

    def __init__(self) -> None:
        super().__init__()
        self.trace: list[str] = []

    async def send_text(self, data: str) -> None:
        self.trace.append("start")
        await asyncio.sleep(0.01)
        self.trace.append("end")
        await super().send_text(data)


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


class FakeGateway:
    """Implementa DispenserGateway sin red; registra lo enviado y las desconexiones."""

    def __init__(self, *, fail_dispense: bool = False) -> None:
        self.disconnected: list[DeviceId] = []
        self.dispensed: list[tuple[DeviceId, DispenseCommand]] = []
        self.fail_dispense = fail_dispense

    def is_connected(self, device_id: DeviceId) -> bool:
        return False

    async def dispense(self, device_id: DeviceId, command: DispenseCommand) -> None:
        if self.fail_dispense:
            raise DeviceNotConnectedError("unreachable")
        self.dispensed.append((device_id, command))

    async def ping(self, device_id: DeviceId) -> None:
        return None

    async def disconnect(self, device_id: DeviceId) -> None:
        self.disconnected.append(device_id)


class InMemoryRegistrationRepository:
    def __init__(self) -> None:
        self.items: dict[DeviceId, DispenserRegistration] = {}

    async def add(self, registration: DispenserRegistration) -> None:
        if registration.id in self.items:
            raise DeviceAlreadyRegisteredError("already registered")
        self.items[registration.id] = registration

    async def get(self, device_id: DeviceId) -> DispenserRegistration | None:
        return self.items.get(device_id)

    async def get_for_update(self, device_id: DeviceId) -> DispenserRegistration | None:
        return self.items.get(device_id)

    async def list_for_owner(self, owner_id: OwnerId) -> list[DispenserRegistration]:
        return [r for r in self.items.values() if r.owner_id == owner_id and r.is_active]

    async def save(self, registration: DispenserRegistration) -> None:
        self.items[registration.id] = registration


class InMemoryDispenseRequestRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, DispenseRequest] = {}

    async def add(self, request: DispenseRequest) -> None:
        open_request = await self.find_open_for_slot(
            request.prescription_id, request.schedule_id, request.scheduled_for
        )
        if open_request is not None:
            raise DispenseAlreadyRequestedError("slot already requested")
        self.items[request.id] = request

    async def get(self, dose_id: UUID) -> DispenseRequest | None:
        return self.items.get(dose_id)

    async def get_for_update(self, dose_id: UUID) -> DispenseRequest | None:
        return self.items.get(dose_id)

    async def find_open_for_slot(
        self, prescription_id: UUID, schedule_id: UUID, scheduled_for: datetime
    ) -> DispenseRequest | None:
        return next(
            (
                r
                for r in self.items.values()
                if r.prescription_id == prescription_id
                and r.schedule_id == schedule_id
                and r.scheduled_for == scheduled_for
                and r.status in OPEN_DISPENSE_STATUSES
            ),
            None,
        )

    async def save(self, request: DispenseRequest) -> None:
        self.items[request.id] = request


class FakeDosePlan:
    """Implementa DosePlanPort: devuelve una toma válida o lanza el error configurado."""

    def __init__(self, *, pills: int = 1, error: Exception | None = None) -> None:
        self.pills = pills
        self.error = error

    async def plan(
        self, *, owner_id: OwnerId, prescription_id: UUID, schedule_id: UUID, scheduled_for: datetime
    ) -> PlannedDose:
        if self.error is not None:
            raise self.error
        return PlannedDose(
            prescription_id=prescription_id,
            schedule_id=schedule_id,
            scheduled_for=scheduled_for.astimezone(UTC),
            pills=self.pills,
        )


class FakeRecorder:
    """Implementa DoseRecorderPort: guarda las tomas que se le piden registrar."""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.recorded: list[tuple[DispenseRequest, datetime]] = []

    async def record_taken(self, request: DispenseRequest, taken_at: datetime) -> None:
        if self.error is not None:
            raise self.error
        self.recorded.append((request, taken_at))


class MutableClock:
    """Reloj que el test puede adelantar."""

    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now(self) -> datetime:
        return self.instant


class InMemoryTelemetryRepository:
    def __init__(self) -> None:
        self.items: list[TelemetryReading] = []

    async def add(self, reading: TelemetryReading) -> None:
        if any(
            r.device_id == reading.device_id and r.recorded_at == reading.recorded_at
            for r in self.items
        ):
            return
        self.items.append(reading)

    async def list_since(self, device_id: DeviceId, since: datetime) -> list[TelemetryReading]:
        found = [r for r in self.items if r.device_id == device_id and r.recorded_at >= since]
        return sorted(found, key=lambda reading: reading.recorded_at)

    async def purge_before(self, cutoff: datetime) -> int:
        before = len(self.items)
        self.items = [r for r in self.items if r.recorded_at >= cutoff]
        return before - len(self.items)