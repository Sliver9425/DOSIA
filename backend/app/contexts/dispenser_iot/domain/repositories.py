from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.contexts.dispenser_iot.domain.entities import DispenseRequest, DispenserRegistration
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

class DispenseRequestRepository(Protocol):
    async def add(self, request: DispenseRequest) -> None:
        """Lanza DispenseAlreadyRequestedError si la franja ya tiene una orden abierta."""

    async def get(self, dose_id: UUID) -> DispenseRequest | None: ...

    async def get_for_update(self, dose_id: UUID) -> DispenseRequest | None: ...

    async def find_open_for_slot(
        self, prescription_id: UUID, schedule_id: UUID, scheduled_for: datetime
    ) -> DispenseRequest | None: ...

    async def save(self, request: DispenseRequest) -> None: ...