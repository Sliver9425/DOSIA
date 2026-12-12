from collections.abc import Sequence
from datetime import timedelta

from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError

MIN_SPAN = timedelta(hours=12)  # menos tiempo de datos no permite extrapolar
MIN_DROP_POINTS = 2  # con menos bajada, la resolución del 1 % domina el resultado
RECHARGE_MIN_JUMP = 5  # una subida de este tamaño se considera recarga, no ruido


def estimate_battery_days(readings: Sequence[TelemetryReading]) -> float | None:
    """Días estimados de autonomía según el ritmo de descarga desde la última recarga.

    Devuelve None si no hay datos suficientes para dar una cifra fiable.
    """
    if len({reading.device_id for reading in readings}) > 1:
        raise InvalidDeviceDataError("Readings belong to different devices")
    ordered = sorted(readings, key=lambda reading: reading.recorded_at)
    if len(ordered) < 2:
        return None

    # La última recarga reinicia la curva de descarga
    start = 0
    for index in range(1, len(ordered)):
        jump = ordered[index].battery.percent - ordered[index - 1].battery.percent
        if jump >= RECHARGE_MIN_JUMP:
            start = index
    first, last = ordered[start], ordered[-1]

    span = last.recorded_at - first.recorded_at
    drop = first.battery.percent - last.battery.percent
    if span < MIN_SPAN or drop < MIN_DROP_POINTS:
        return None

    drop_per_day = drop / (span / timedelta(days=1))
    return last.battery.percent / drop_per_day