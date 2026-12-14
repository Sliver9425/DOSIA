from datetime import timedelta

from app.contexts.dispenser_iot.application.telemetry import PurgeTelemetryUseCase
from app.contexts.dispenser_iot.infrastructure.telemetry_repository import (
    SqlAlchemyTelemetryRepository,
)
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.database import SqlAlchemyUnitOfWork, get_session_factory


async def purge_old_telemetry() -> None:
    retention = timedelta(days=get_settings().telemetry_retention_days)
    async with get_session_factory()() as session:
        use_case = PurgeTelemetryUseCase(
            SqlAlchemyTelemetryRepository(session),
            SqlAlchemyUnitOfWork(session),
            SystemClock(),
            retention,
        )
        await use_case.execute()