from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.value_objects import DeviceId
from app.contexts.dispenser_iot.infrastructure.mappers import sample_to_domain
from app.contexts.dispenser_iot.infrastructure.models import TelemetrySampleRow


class SqlAlchemyTelemetryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, reading: TelemetryReading) -> None:
        statement = (
            insert(TelemetrySampleRow)
            .values(
                device_id=reading.device_id.value,
                recorded_at=reading.recorded_at,
                battery_percent=reading.battery.percent,
                state=reading.state.value,
            )
            .on_conflict_do_nothing(index_elements=["device_id", "recorded_at"])
        )
        await self._session.execute(statement)

    async def list_since(self, device_id: DeviceId, since: datetime) -> list[TelemetryReading]:
        statement = (
            select(TelemetrySampleRow)
            .where(
                TelemetrySampleRow.device_id == device_id.value,
                TelemetrySampleRow.recorded_at >= since,
            )
            .order_by(TelemetrySampleRow.recorded_at)
        )
        result = await self._session.execute(statement)
        return [sample_to_domain(row) for row in result.scalars()]

    async def purge_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(TelemetrySampleRow).where(TelemetrySampleRow.recorded_at < cutoff)
        )
        return result.rowcount or 0