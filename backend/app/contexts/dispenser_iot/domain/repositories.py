from typing import Protocol

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId


class DispenserRegistrationRepository(Protocol):
    async def add(self, registration: DispenserRegistration) -> None:
        """Lanza DeviceAlreadyRegisteredError si el identificador ya existe."""

    async def get(self, device_id: DeviceId) -> DispenserRegistration | None: ...

    async def get_for_update(self, device_id: DeviceId) -> DispenserRegistration | None:
        """Como `get`, pero bloquea el registro hasta el commit."""

    async def list_for_owner(self, owner_id: OwnerId) -> list[DispenserRegistration]:
        """Registros activos (no dados de baja) del propietario."""

    async def save(self, registration: DispenserRegistration) -> None: ...