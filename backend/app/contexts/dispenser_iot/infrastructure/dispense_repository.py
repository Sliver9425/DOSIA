from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import (
    DispenseAlreadyRequestedError,
    DispenserNotFoundError,
)
from app.contexts.dispenser_iot.domain.value_objects import OPEN_DISPENSE_STATUSES
from app.contexts.dispenser_iot.infrastructure.mappers import (
    apply_request,
    request_to_domain,
    request_to_row,
)
from app.contexts.dispenser_iot.infrastructure.models import DispenseRequestRow


class SqlAlchemyDispenseRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, request: DispenseRequest) -> None:
        try:
            async with self._session.begin_nested():
                self._session.add(request_to_row(request))
                await self._session.flush()
        except IntegrityError as exc:
            if "uq_dispense_requests_open_slot" in str(exc.orig):
                raise DispenseAlreadyRequestedError(
                    "This dose already has an open dispense request"
                ) from exc
            raise

    async def get(self, dose_id: UUID) -> DispenseRequest | None:
        row = await self._session.get(DispenseRequestRow, dose_id, populate_existing=True)
        return request_to_domain(row) if row is not None else None

    async def get_for_update(self, dose_id: UUID) -> DispenseRequest | None:
        row = await self._session.get(
            DispenseRequestRow, dose_id, with_for_update=True, populate_existing=True
        )
        return request_to_domain(row) if row is not None else None

    async def find_open_for_slot(
        self, prescription_id: UUID, schedule_id: UUID, scheduled_for: datetime
    ) -> DispenseRequest | None:
        statement = (
            select(DispenseRequestRow)
            .where(
                DispenseRequestRow.prescription_id == prescription_id,
                DispenseRequestRow.schedule_id == schedule_id,
                DispenseRequestRow.scheduled_for == scheduled_for,
                DispenseRequestRow.status.in_([s.value for s in OPEN_DISPENSE_STATUSES]),
            )
            .execution_options(populate_existing=True)
        )
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return request_to_domain(row) if row is not None else None

    async def save(self, request: DispenseRequest) -> None:
        row = await self._session.get(DispenseRequestRow, request.id, populate_existing=True)
        if row is None:
            raise DispenserNotFoundError("Dispense request not found")
        apply_request(row, request)
        await self._session.flush()