from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.contexts.dispenser_iot.domain.entities import DispenseRequest, Dispenser
from app.contexts.dispenser_iot.domain.value_objects import (
    DeviceId,
    DispenseCommand,
    OwnerId,
)


class DispenserGateway(Protocol):
    """Canal de salida hacia los pastilleros.

    `dispense` y `ping` lanzan DeviceNotConnectedError si no hay conexión o el envío falla.
    """

    def is_connected(self, device_id: DeviceId) -> bool: ...

    async def dispense(self, device_id: DeviceId, command: DispenseCommand) -> None: ...

    async def ping(self, device_id: DeviceId) -> None: ...

    async def disconnect(self, device_id: DeviceId) -> None:
        """Cierra la conexión si existe. No falla si no hay ninguna."""


class DispenserStateStore(Protocol):
    """Estado vivo de los pastilleros (batería, atasco, última señal)."""

    async def get(self, device_id: DeviceId) -> Dispenser | None: ...

    async def save(self, dispenser: Dispenser) -> None: ...


@dataclass(frozen=True, slots=True)
class PlannedDose:
    """Lo que el contexto de recetas confirma sobre una toma concreta."""

    prescription_id: UUID
    schedule_id: UUID
    scheduled_for: datetime
    pills: int


class DosePlanPort(Protocol):
    """Consulta al contexto de recetas (la implementa un adaptador en app/integrations)."""

    async def plan(
        self,
        *,
        owner_id: OwnerId,
        prescription_id: UUID,
        schedule_id: UUID,
        scheduled_for: datetime,
    ) -> PlannedDose:
        """Confirma que la toma existe, es del paciente y sigue pendiente.

        Lanza PlannedDoseNotFoundError o DoseAlreadyCompletedError.
        """


class DoseRecorderPort(Protocol):
    """Registra la toma en el contexto de recetas (la implementa app/integrations)."""

    async def record_taken(self, request: DispenseRequest, taken_at: datetime) -> None:
        """Idempotente. Lanza DoseRecordingFailedError si no se puede registrar."""