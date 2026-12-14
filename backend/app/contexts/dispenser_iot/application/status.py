from dataclasses import dataclass
from datetime import datetime, timedelta

from app.contexts.dispenser_iot.domain.battery_forecast import estimate_battery_days
from app.contexts.dispenser_iot.domain.exceptions import DispenserNotFoundError
from app.contexts.dispenser_iot.domain.ports import DispenserStateStore
from app.contexts.dispenser_iot.domain.repositories import (
    DispenserRegistrationRepository,
    TelemetryRepository,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    DeviceId,
    DispenserStatus,
    OwnerId,
)
from app.core.clock import Clock

FORECAST_WINDOW = timedelta(days=14)


@dataclass(frozen=True, slots=True)
class DispenserStatusView:
    device_id: DeviceId
    name: str
    status: DispenserStatus
    battery_percent: int | None
    battery_days_remaining: float | None  # None = datos insuficientes ("calculando")
    last_seen_at: datetime | None


class GetDispenserStatusUseCase:
    def __init__(
        self,
        registrations: DispenserRegistrationRepository,
        states: DispenserStateStore,
        samples: TelemetryRepository,
        clock: Clock,
    ) -> None:
        self._registrations = registrations
        self._states = states
        self._samples = samples
        self._clock = clock

    async def execute(self, owner_id: OwnerId, device_id: DeviceId) -> DispenserStatusView:
        registration = await self._registrations.get(device_id)
        if (
            registration is None
            or registration.owner_id != owner_id
            or not registration.is_active
        ):
            raise DispenserNotFoundError("Dispenser not found")

        now = self._clock.now()
        live = await self._states.get(device_id)
        history = await self._samples.list_since(device_id, now - FORECAST_WINDOW)
        last_sample = history[-1] if history else None

        # Estado en vivo si lo hay; tras reiniciar el servidor se recupera lo último guardado
        status = live.status_at(now) if live is not None else DispenserStatus.DISCONNECTED
        battery = live.battery if live is not None and live.battery is not None else None
        if battery is None and last_sample is not None:
            battery = last_sample.battery
        last_seen = live.last_seen_at if live is not None else None
        if last_seen is None and last_sample is not None:
            last_seen = last_sample.recorded_at

        days = estimate_battery_days(history)
        return DispenserStatusView(
            device_id=device_id,
            name=registration.name.value,
            status=status,
            battery_percent=battery.percent if battery is not None else None,
            battery_days_remaining=round(days, 1) if days is not None else None,
            last_seen_at=last_seen,
        )