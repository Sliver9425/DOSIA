from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import (
    DeviceAlreadyRegisteredError,
    DispenserNotFoundError,
)
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId
from app.contexts.dispenser_iot.infrastructure.mappers import (
    apply_registration,
    registration_to_domain,
    registration_to_row,
)
from app.contexts.dispenser_iot.infrastructure.models import DispenserRow


class SqlAlchemyDispenserRegistrationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, registration: DispenserRegistration) -> None:
        try:
            async with self._session.begin_nested():
                self._session.add(registration_to_row(registration))
                await self._session.flush()
        except IntegrityError as exc:
            raise DeviceAlreadyRegisteredError("Device id is already registered") from exc

    async def get(self, device_id: DeviceId) -> DispenserRegistration | None:
        row = await self._session.get(DispenserRow, device_id.value, populate_existing=True)
        return registration_to_domain(row) if row is not None else None

    async def get_for_update(self, device_id: DeviceId) -> DispenserRegistration | None:
        row = await self._session.get(
            DispenserRow, device_id.value, with_for_update=True, populate_existing=True
        )
        return registration_to_domain(row) if row is not None else None

    async def list_for_owner(self, owner_id: OwnerId) -> list[DispenserRegistration]:
        statement = (
            select(DispenserRow)
            .where(DispenserRow.owner_id == owner_id, DispenserRow.revoked_at.is_(None))
            .order_by(DispenserRow.registered_at)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(statement)
        return [registration_to_domain(row) for row in result.scalars()]

    async def save(self, registration: DispenserRegistration) -> None:
        row = await self._session.get(
            DispenserRow, registration.id.value, populate_existing=True
        )
        if row is None:
            raise DispenserNotFoundError("Dispenser not found")
        apply_registration(row, registration)
        await self._session.flush()