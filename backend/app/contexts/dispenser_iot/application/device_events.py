import logging
from dataclasses import dataclass
from uuid import UUID

from app.contexts.dispenser_iot.domain.entities import Dispenser, TelemetryReading
from app.contexts.dispenser_iot.domain.exceptions import InvalidStateTransitionError
from app.contexts.dispenser_iot.domain.ports import DispenserStateStore
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    OperationalState,
)
from app.core.clock import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class HeartbeatReceived:
    battery_percent: int
    state: OperationalState


@dataclass(frozen=True, slots=True)
class DoseDispensedReported:
    dose_id: UUID


@dataclass(frozen=True, slots=True)
class DoseTakenReported:
    dose_id: UUID


@dataclass(frozen=True, slots=True)
class JamReported:
    dose_id: UUID | None


DeviceEvent = HeartbeatReceived | DoseDispensedReported | DoseTakenReported | JamReported


class ProcessDeviceEventUseCase:
    """Aplica al estado del pastillero los eventos que envía el propio dispositivo."""

    def __init__(self, states: DispenserStateStore, clock: Clock) -> None:
        self._states = states
        self._clock = clock

    async def execute(self, device_id: DeviceId, event: DeviceEvent) -> None:
        now = self._clock.now()
        dispenser = await self._states.get(device_id) or Dispenser(id=device_id)
        match event:
            case HeartbeatReceived(battery_percent=percent, state=state):
                dispenser.record_heartbeat(
                    TelemetryReading(
                        device_id=device_id,
                        battery=BatteryLevel(percent),
                        state=state,
                        recorded_at=now,
                    )
                )
            case DoseDispensedReported():
                try:
                    dispenser.confirm_dispensed(now)
                except InvalidStateTransitionError:
                    # El dispositivo manda: tras un reinicio del servidor se perdió el estado previo
                    logger.info("DOSE_DISPENSED without a known dispense for %s", device_id)
                    dispenser.mark_seen(now)
            case JamReported():
                dispenser.report_jam(now)
            case DoseTakenReported():
                dispenser.mark_seen(now)  # el registro de toma se crea en DOS-22
        await self._states.save(dispenser)