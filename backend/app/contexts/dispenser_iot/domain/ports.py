from typing import Protocol

from app.contexts.dispenser_iot.domain.entities import Dispenser
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenseCommand


class DispenserStateStore(Protocol):
    """Estado vivo de los pastilleros (batería, atasco, última señal)."""

    async def get(self, device_id: DeviceId) -> Dispenser | None: ...

    async def save(self, dispenser: Dispenser) -> None: ...


class DispenserGateway(Protocol):
    """Comunicación en tiempo real con los dispositivos dispensadores."""

    def is_connected(self, device_id: DeviceId) -> bool: ...

    async def dispense(self, device_id: DeviceId, command: DispenseCommand) -> None: ...

    async def ping(self, device_id: DeviceId) -> None: ...

    async def disconnect(self, device_id: DeviceId) -> None:
        """Cierra la conexión si existe. No falla si no hay ninguna."""