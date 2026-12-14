from datetime import timedelta

from app.contexts.dispenser_iot.domain.entities import TelemetryReading

SAMPLE_INTERVAL = timedelta(minutes=15)


def should_store_sample(previous: TelemetryReading | None, current: TelemetryReading) -> bool:
    """Muestreo: se guarda el primer latido, cada cambio de estado y uno por intervalo."""
    if previous is None or current.state != previous.state:
        return True
    return current.recorded_at - previous.recorded_at >= SAMPLE_INTERVAL