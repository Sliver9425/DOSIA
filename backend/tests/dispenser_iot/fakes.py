import asyncio
from datetime import datetime
from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import DeviceAlreadyRegisteredError
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId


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
    """Implementa DispenserGateway sin red; registra las desconexiones pedidas."""

    def __init__(self) -> None:
        self.disconnected: list[DeviceId] = []

    def is_connected(self, device_id: DeviceId) -> bool:
        return False

    async def dispense(self, device_id: DeviceId, command: object) -> None:
        return None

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