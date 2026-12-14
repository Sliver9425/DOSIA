from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.prescription.domain.entities import DoseLog, Prescription
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
    PrescriptionNotFoundError,
)
from app.contexts.prescription.domain.repositories import LoggedSlot
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    PatientId,
    PrescriptionId,
    ScheduleId,
)
from app.contexts.prescription.infrastructure.mappers import (
    apply_prescription,
    dose_log_to_domain,
    dose_log_to_row,
    prescription_to_domain,
    prescription_to_row,
)
from app.contexts.prescription.infrastructure.models import DoseLogRow, PrescriptionRow


class SqlAlchemyPrescriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, prescription: Prescription) -> None:
        self._session.add(prescription_to_row(prescription))
        await self._session.flush()

    async def get(self, prescription_id: PrescriptionId) -> Prescription | None:
        row = await self._session.get(PrescriptionRow, prescription_id, populate_existing=True)
        return prescription_to_domain(row) if row is not None else None

    async def get_for_update(self, prescription_id: PrescriptionId) -> Prescription | None:
        row = await self._session.get(
            PrescriptionRow, prescription_id, with_for_update=True, populate_existing=True
        )
        return prescription_to_domain(row) if row is not None else None

    async def list_active_for_patient(self, patient_id: PatientId) -> list[Prescription]:
        statement = (
            select(PrescriptionRow)
            .where(PrescriptionRow.patient_id == patient_id, PrescriptionRow.active.is_(True))
            .order_by(PrescriptionRow.created_at)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(statement)
        return [prescription_to_domain(row) for row in result.scalars()]

    async def list_for_patient(self, patient_id: PatientId) -> list[Prescription]:
        statement = (
            select(PrescriptionRow)
            .where(PrescriptionRow.patient_id == patient_id)
            .order_by(PrescriptionRow.created_at)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(statement)
        return [prescription_to_domain(row) for row in result.scalars()]

    async def save(self, prescription: Prescription) -> None:
        row = await self._session.get(PrescriptionRow, prescription.id, populate_existing=True)
        if row is None:
            raise PrescriptionNotFoundError("Prescription not found")
        apply_prescription(row, prescription)
        await self._session.flush()

    async def list_active(self) -> list[Prescription]:
        statement = (
            select(PrescriptionRow)
            .where(PrescriptionRow.active.is_(True))
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(statement)
        return [prescription_to_domain(row) for row in result.scalars()]

class SqlAlchemyDoseLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, dose_log: DoseLog) -> None:
        try:
            # SAVEPOINT: una violación de unicidad no invalida el resto de la transacción
            async with self._session.begin_nested():
                self._session.add(dose_log_to_row(dose_log))
                await self._session.flush()
        except IntegrityError as exc:
            detail = str(exc.orig)
            if "uq_dose_logs_client_event_id" in detail:
                raise DuplicateClientEventError("client_event_id already exists") from exc
            if "uq_dose_logs_slot" in detail:
                raise DoseAlreadyRegisteredError("This dose was already registered") from exc
            raise

    async def get_by_client_event_id(self, client_event_id: ClientEventId) -> DoseLog | None:
        statement = select(DoseLogRow).where(DoseLogRow.client_event_id == client_event_id)
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return dose_log_to_domain(row) if row is not None else None

    async def get_by_slot(
        self, prescription_id: PrescriptionId, schedule_id: ScheduleId, scheduled_for: datetime
    ) -> DoseLog | None:
        statement = select(DoseLogRow).where(
            DoseLogRow.prescription_id == prescription_id,
            DoseLogRow.schedule_id == schedule_id,
            DoseLogRow.scheduled_for == scheduled_for,
        )
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return dose_log_to_domain(row) if row is not None else None

    async def list_logged_slots(
        self, prescription_ids: Sequence[PrescriptionId], *, since: datetime, until: datetime
    ) -> set[LoggedSlot]:
        if not prescription_ids:
            return set()
        statement = select(
            DoseLogRow.prescription_id, DoseLogRow.schedule_id, DoseLogRow.scheduled_for
        ).where(
            DoseLogRow.prescription_id.in_(list(prescription_ids)),
            DoseLogRow.scheduled_for >= since,
            DoseLogRow.scheduled_for <= until,
        )
        rows = (await self._session.execute(statement)).all()
        return {
            (PrescriptionId(row.prescription_id), ScheduleId(row.schedule_id), row.scheduled_for)
            for row in rows
        }    