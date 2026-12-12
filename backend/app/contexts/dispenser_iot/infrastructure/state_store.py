from app.contexts.dispenser_iot.domain.entities import Dispenser
from app.contexts.dispenser_iot.domain.value_objects import DeviceId


class InMemoryDispenserStateStore:
    """Estado vivo de los pastilleros. Volátil: válido solo con un único proceso."""

    def __init__(self) -> None:
        self._items: dict[DeviceId, Dispenser] = {}

    async def get(self, device_id: DeviceId) -> Dispenser | None:
        return self._items.get(device_id)

    async def save(self, dispenser: Dispenser) -> None:
        self._items[dispenser.id] = dispenser