import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta

from app.contexts.dispenser_iot.application.device_events import DeviceEvent, HeartbeatReceived
from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.repositories import TelemetryRepository
from app.contexts.dispenser_iot.domain.telemetry_policy import should_store_sample
from app.contexts.dispenser_iot.domain.value_objects import BatteryLevel, DeviceId
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

TelemetryStore = Callable[[TelemetryReading], Awaitable[None]]


class RecordTelemetryUseCase:
    def __init__(self, samples: TelemetryRepository, uow: UnitOfWork) -> None:
        self._samples = samples
        self._uow = uow

    async def execute(self, reading: TelemetryReading) -> None:
        await self._samples.add(reading)
        await self._uow.commit()


class PurgeTelemetryUseCase:
    def __init__(
        self, samples: TelemetryRepository, uow: UnitOfWork, clock: Clock, retention: timedelta
    ) -> None:
        self._samples = samples
        self._uow = uow
        self._clock = clock
        self._retention = retention

    async def execute(self) -> int:
        deleted = await self._samples.purge_before(self._clock.now() - self._retention)
        await self._uow.commit()
        if deleted:
            logger.info("Purged %d telemetry samples", deleted)
        return deleted


class TelemetrySampler:
    """Decide qué latidos se guardan y los envía a `store`.

    Recuerda en memoria la última lectura guardada de cada dispositivo. Si guardar falla, no la
    actualiza: el siguiente latido lo reintenta y el dispositivo no se entera.
    """

    def __init__(self, store: TelemetryStore, clock: Clock) -> None:
        self._store = store
        self._clock = clock
        self._last_stored: dict[DeviceId, TelemetryReading] = {}

    async def on_event(self, device_id: DeviceId, event: DeviceEvent) -> None:
        if not isinstance(event, HeartbeatReceived):
            return
        reading = TelemetryReading(
            device_id=device_id,
            battery=BatteryLevel(event.battery_percent),
            state=event.state,
            recorded_at=self._clock.now(),
        )
        if not should_store_sample(self._last_stored.get(device_id), reading):
            return
        try:
            await self._store(reading)
        except Exception:
            logger.warning("Could not store telemetry for %s", device_id, exc_info=True)
            return
        self._last_stored[device_id] = reading