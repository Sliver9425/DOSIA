from typing import Protocol

from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenseCommand


class DispenserGateway(Protocol):
    """Canal de salida hacia los pastilleros.

    `dispense` y `ping` lanzan DeviceNotConnectedError si no hay conexión o el envío falla.
    """

    def is_connected(self, device_id: DeviceId) -> bool: ...

    async def dispense(self, device_id: DeviceId, command: DispenseCommand) -> None: ...

    async def ping(self, device_id: DeviceId) -> None: ...

    async def disconnect(self, device_id: DeviceId) -> None:
        """Cierra la conexión si existe. No falla si no hay ninguna."""